"""Deletion confirmations bind exact resources; presentation never mutates history."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from pathlib import Path
from threading import Event
from hashlib import sha256

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QLabel, QMessageBox, QApplication, QPushButton
from anchor_desktop.product_gateway import DesktopProductGateway
from anchor_desktop.app import MainWindow
from anchor_desktop.pages import ManagementPage, SaveListPage, confirm_resource_removal, ResourceRemovalDialog
from anchor_desktop.navigation import Route
from anchor_desktop.widgets import TypewriterOpening
from cognitive_world.core.persistence import HmacPersistenceTrust
from cognitive_world.runtime.save_manager import SaveManager, SaveError
from cognitive_world.content.persistence import scenario_snapshot_codec
from cognitive_world.player.input_understanding import InputUnderstandingStatus, PlayerInputAssessment

PACKAGES = Path(__file__).parents[1] / "src/anchor_desktop/worlds"
TRUST = HmacPersistenceTrust(b"management-test-key" * 4)


def host(tmp_path, provider=None, **kwargs):
    return DesktopProductGateway(PACKAGES, saves_root=tmp_path / "saves",
        trust_supplier=lambda: TRUST, input_understanding_provider=provider or object(), **kwargs)


def enter(gateway):
    gateway.begin_world("rain-harbor")
    gateway._entry.result(timeout=5)
    assert gateway.entry_status().state == "ready"
    return gateway._active


def save(gateway):
    gateway.begin_save()
    gateway._save.result(timeout=5)
    return gateway.save_status().save_id


def tree(root):
    return {str(p.relative_to(root)):sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file()} if root.exists() else {}


def remove(gateway, preview):
    gateway.begin_removal(preview.token)
    return gateway._removal.result(timeout=5)


@pytest.mark.parametrize("asynchronous", [False, True], ids=["direct", "worker"])
def test_p42_preview_cannot_publish_after_cutoff(tmp_path, monkeypatch, asynchronous):
    gateway = host(tmp_path)
    inspect = gateway._management_snapshot
    calls = []

    def paused(world_id):
        calls.append(world_id)
        result = inspect(world_id)
        assert not gateway._lock._is_owned()
        with pytest.raises(BlockingIOError):
            gateway.close()
        return result

    monkeypatch.setattr(gateway, "_management_snapshot", paused)
    try:
        with pytest.raises(RuntimeError, match="host_closed"):
            if asynchronous:
                gateway.prepare_removal_async("package", "rain-harbor").result(timeout=5)
            else:
                gateway.prepare_removal("package", "rain-harbor")
        with pytest.raises(RuntimeError, match="host_closed"):
            gateway.prepare_removal("package", "rain-harbor")
        claim, = (item for item in gateway._operation_history if item.scope.kind == "removal_preview")
        assert claim.stages["inspect"].outcome == "RETURNED"
        assert claim.stages["publish"].state == "NOT_ENTERED"
        assert gateway._removal_plans == {}
        assert calls == ["rain-harbor"]
    finally:
        gateway._executor.shutdown(wait=True)


def test_p42_visibility_writer_reentry_seals_without_inheriting_lock(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    observations = []

    def writer(hidden):
        assert not gateway._lock._is_owned()
        with ThreadPoolExecutor(max_workers=1) as other:
            before = other.submit(gateway._close_snapshot).result(timeout=5)
        assert not before.admission_sealed
        with pytest.raises(BlockingIOError) as collision:
            gateway.close()
        with pytest.raises(RuntimeError, match="host_closed"):
            gateway.restore_package_visibility("rain-harbor")
        observations.append((hidden, collision.value))

    gateway = host(tmp_path, hidden_world_ids=("rain-harbor",), package_visibility_writer=writer)
    try:
        gateway.restore_package_visibility("rain-harbor")
        assert len(observations) == 1
        hidden, failure = observations[0]
        assert hidden == () and not gateway.package_hidden("rain-harbor")
        snapshot = gateway._close_snapshot()
        assert snapshot.failure is failure and snapshot.collision
        assert all(state == "NOT_ENTERED" for _, state, *_ in snapshot.stages)
        with pytest.raises(BlockingIOError) as repeated:
            gateway.close()
        assert repeated.value is failure and len(observations) == 1
    finally:
        gateway._executor.shutdown(wait=True)


@pytest.mark.parametrize("kind", ["package", "save", "instance"])
def test_p42_each_removal_effect_is_gated_after_worker_inspection(tmp_path, monkeypatch, kind):
    gateway = host(tmp_path)
    effects = []
    if kind != "package":
        session = enter(gateway)
        save_id = save(gateway)
        if kind == "save":
            gateway.leave_world()
    target_id = save_id if kind == "save" else None
    preview = gateway.prepare_removal(kind, "rain-harbor", target_id)
    inspect = gateway._management_snapshot

    def collide(world_id):
        result = inspect(world_id)
        with pytest.raises(BlockingIOError):
            gateway.close()
        return result

    monkeypatch.setattr(gateway, "_management_snapshot", collide)
    monkeypatch.setattr(gateway, "_set_package_hidden", lambda *args: effects.append(args))
    monkeypatch.setattr(gateway, "_save_manager", lambda *args: effects.append(args))
    monkeypatch.setattr(gateway, "_leave_claimed", lambda *args: effects.append(args))
    try:
        result = remove(gateway, preview)
        assert result.state == "failed" and result.error_code == "removal_rejected"
        assert effects == [] and preview.token not in gateway._removal_plans
        assert gateway._close_snapshot().collision
        if kind == "instance":
            assert gateway._active is session
            assert session._close_snapshot().state == "NOT_STARTED"
            session.close()
    finally:
        gateway._executor.shutdown(wait=True)


def test_p42_management_instance_leave_uses_parent_claim(tmp_path, monkeypatch):
    gateway = host(tmp_path)
    session = enter(gateway)
    original = session.close
    calls = []

    def close_session():
        assert not gateway._lock._is_owned()
        with gateway._lock:
            owner, = (claim for claim in gateway._claims if claim.scope.kind == "remove_instance")
            assert owner.scope.kind == "remove_instance" and owner.scope.target[0] is session
        with pytest.raises(PermissionError, match="outside"):
            gateway._leave_claimed(owner, object())
        with pytest.raises(BlockingIOError):
            gateway.close()
        calls.append(session)
        original()

    monkeypatch.setattr(session, "close", close_session)
    try:
        assert remove(gateway, gateway.prepare_removal("instance", "rain-harbor")).state == "completed"
        snapshot = gateway._close_snapshot()
        assert calls == [session]
        assert gateway._active is None and snapshot.retired_sessions[0][0] is session
        assert snapshot.retired_sessions[0][1] is gateway.creation_attempts()[0]
        assert all(state == "NOT_ENTERED" for _, state, *_ in snapshot.stages)
    finally:
        gateway._executor.shutdown(wait=True)


def test_bundled_removal_is_explicit_hiding_without_deleting_sources_or_saves(tmp_path):
    written=[]
    gateway=host(tmp_path, package_visibility_writer=written.append)
    try:
        enter(gateway); sid=save(gateway); gateway.leave_world()
        before_sources, before_saves=tree(PACKAGES), tree(tmp_path/"saves")
        cancelled=gateway.prepare_removal("package","rain-harbor")
        assert cancelled.target_id=="rain-harbor" and not cancelled.irreversible
        assert "1" in cancelled.retained and "不删除" in cancelled.removed
        gateway.cancel_removal(cancelled.token)
        assert not written and tree(tmp_path/"saves")==before_saves
        with pytest.raises(KeyError): gateway.begin_removal(cancelled.token)
        assert remove(gateway,gateway.prepare_removal("package","rain-harbor")).state=="completed"
        assert gateway.list_worlds()==()
        assert gateway.management_worlds()
        assert gateway.list_saves("rain-harbor")[0].id==sid
        assert tree(PACKAGES)==before_sources and tree(tmp_path/"saves")==before_saves
        assert written==[("rain-harbor",)]
        gateway.begin_restore("rain-harbor",sid)
        gateway._entry.result(timeout=5)
        assert gateway.entry_status().state=="ready"
        gateway.leave_world()
        gateway.restore_package_visibility("rain-harbor")
        assert gateway.list_worlds()[0].title=="灰域之外"
    finally: gateway.close()


def test_package_dependency_change_rejects_stale_confirmation(tmp_path):
    first,peer=host(tmp_path),host(tmp_path)
    try:
        preview=first.prepare_removal("package","rain-harbor")
        enter(peer); sid=save(peer);peer.leave_world()
        assert remove(first,preview).state=="failed"
        assert not first.package_hidden("rain-harbor")
        assert first.list_saves("rain-harbor")[0].id==sid
    finally: first.close();peer.close()


def test_live_instance_deletion_cancels_late_action_and_preserves_save(tmp_path):
    started,release=Event(),Event()
    class Blocked:
        def understand(self, request, *, authorized_targets):
            started.set();assert release.wait(5)
            return PlayerInputAssessment(InputUnderstandingStatus.ACTION,"open","push the closed door",authorized_targets[0])
    gateway=host(tmp_path,Blocked())
    try:
        session=enter(gateway);sid=save(gateway)
        request_id=gateway.submit_input("open")
        handle=gateway._handles[request_id]
        assert started.wait(2)
        history=session.runtime.context.event_history.get_events()
        preview=gateway.prepare_removal("instance","rain-harbor")
        assert preview.target_id==session.runtime.context.event_history.timeline_id
        assert preview.irreversible and "1" in preview.retained
        assert remove(gateway,preview).state=="completed"
        assert gateway._active is None and session.runtime.write_fence.frozen
        release.set()
        session.player_tasks.completion(handle).result(timeout=4)
        assert session.runtime.context.event_history.get_events()==history
        assert gateway.list_saves("rain-harbor")[0].id==sid
    finally:release.set();gateway.close()


def test_old_instance_confirmation_cannot_close_a_new_instance(tmp_path):
    gateway=host(tmp_path)
    try:
        first=enter(gateway)
        preview=gateway.prepare_removal("instance","rain-harbor")
        gateway.cancel_removal(gateway.prepare_removal("instance","rain-harbor").token)
        assert gateway._active is first and not first.runtime.write_fence.frozen
        gateway.leave_world();second=enter(gateway)
        assert remove(gateway,preview).state=="failed"
        assert gateway._active is second and not second.runtime.write_fence.frozen
    finally:gateway.close()


def test_save_deletion_preserves_other_slot_resources_and_is_single_use(tmp_path):
    gateway=host(tmp_path)
    try:
        enter(gateway);one,two=save(gateway),save(gateway);gateway.leave_world()
        before=tree(tmp_path/"saves")
        cancelled=gateway.prepare_removal("save","rain-harbor",one)
        assert cancelled.irreversible and "1" in cancelled.retained
        gateway.cancel_removal(cancelled.token)
        assert tree(tmp_path/"saves")==before
        preview=gateway.prepare_removal("save","rain-harbor",one)
        assert remove(gateway,preview).state=="completed"
        with pytest.raises(KeyError):gateway.begin_removal(preview.token)
        assert [item.id for item in gateway.list_saves("rain-harbor")]==[two]
        manager=SaveManager(tmp_path/"saves/rain-harbor",trust=TRUST,codec=scenario_snapshot_codec())
        record=manager.list_saves()[0]
        manager.load_verified(two,timeline_id=record.timeline_id)
        assert all(manager._blob_path(ref).exists() for ref in record.resource_ids)
    finally:gateway.close()


def test_save_catalog_fingerprint_rechecked_inside_manager_lock(tmp_path):
    gateway=host(tmp_path)
    try:
        enter(gateway);one=save(gateway);gateway.leave_world()
        manager=SaveManager(tmp_path/"saves/rain-harbor",trust=TRUST,codec=scenario_snapshot_codec())
        fingerprint=manager.manual_deletion_fingerprint(one)
        enter(gateway);two=save(gateway);gateway.leave_world()
        with pytest.raises(SaveError,match="stale"):
            manager.delete_manual_save(one,expected_catalog_sha256=fingerprint)
        assert {item.id for item in gateway.list_saves("rain-harbor")}=={one,two}
    finally:gateway.close()


def test_active_save_or_busy_restore_cannot_be_deleted(tmp_path):
    gateway=host(tmp_path)
    try:
        enter(gateway);sid=save(gateway)
        with pytest.raises(RuntimeError,match="active"):
            gateway.prepare_removal("save","rain-harbor",sid)
        gateway.leave_world();gateway.begin_restore("rain-harbor",sid)
        with pytest.raises(RuntimeError,match="progress"):
            gateway.prepare_removal("save","rain-harbor",sid)
        gateway._entry.result(timeout=5)
    finally:gateway.close()


def test_cleanup_failure_is_reported_as_already_committed(tmp_path,monkeypatch):
    gateway=host(tmp_path)
    try:
        enter(gateway);one,two=save(gateway),save(gateway);gateway.leave_world()
        preview=gateway.prepare_removal("save","rain-harbor",one)
        original = SaveManager._collect_unreferenced
        def fail(manager, records):
            if one not in records:
                raise OSError("cleanup unavailable")
            return original(manager, records)
        monkeypatch.setattr(SaveManager,"_collect_unreferenced",fail)
        assert remove(gateway,preview).state=="completed_cleanup_pending"
        assert [item.id for item in gateway.list_saves("rain-harbor")]==[two]
    finally:gateway.close()


@pytest.mark.parametrize("operation",["package","instance","save"])
@pytest.mark.parametrize("confirm",[False,True])
def test_real_confirmation_dialog_names_exact_target_and_cancel_has_no_effect(qtbot,tmp_path,operation,confirm):
    gateway=host(tmp_path)
    page=ManagementPage(gateway,Route("management"))
    qtbot.addWidget(page)
    try:
        if operation in {"instance","save"}:enter(gateway)
        sid=save(gateway) if operation=="save" else None
        if operation=="save":gateway.leave_world()
        preview=gateway.prepare_removal(operation,"rain-harbor",sid)
        before=tree(tmp_path/"saves")
        def respond():
            dialog=QApplication.activeModalWidget()
            assert isinstance(dialog,ResourceRemovalDialog)
            assert dialog.details.itemAtPosition(1,1).widget().text()==preview.target_id
            assert dialog.details.itemAtPosition(3,0).widget().text()=="保留"
            assert ("不可撤销" in dialog.warning.text())==preview.irreversible
            button=next(item for item in dialog.actions.buttons() if item.text().startswith("确认") if confirm) if confirm else next(item for item in dialog.actions.buttons() if item.text()=="取消")
            button.click()
        QTimer.singleShot(0,respond)
        decision=confirm_resource_removal(page,preview)
        assert decision is confirm
        if confirm:
            assert remove(gateway,preview).state=="completed"
        else:
            gateway.cancel_removal(preview.token)
            assert tree(tmp_path/"saves")==before
            assert gateway.package_hidden("rain-harbor") is False
            if operation=="instance":assert gateway._active is not None
    finally:gateway.close()


def test_save_ui_refreshes_only_after_confirmed_completion(qtbot,tmp_path,monkeypatch):
    gateway=host(tmp_path)
    try:
        enter(gateway);one,two=save(gateway),save(gateway);gateway.leave_world()
        page=SaveListPage(gateway,Route("saves",{"world_id":"rain-harbor"}))
        qtbot.addWidget(page);page.list.setCurrentRow(0)
        selected=page.list.currentItem().data(Qt.ItemDataRole.UserRole)
        monkeypatch.setattr("anchor_desktop.pages.confirm_resource_removal",lambda *args:False)
        page.delete_selected()
        qtbot.waitUntil(lambda:not page._removing,timeout=5000)
        assert page.list.count()==2
        monkeypatch.setattr("anchor_desktop.pages.confirm_resource_removal",lambda *args:True)
        page.delete_selected();page.delete_selected()
        qtbot.waitUntil(lambda:page.list.count()==1,timeout=5000)
        assert page.list.item(0).data(Qt.ItemDataRole.UserRole)!=selected
    finally:gateway.close()


def stage(qtbot,tmp_path,provider=None):
    gateway=host(tmp_path,provider);enter(gateway)
    window=MainWindow(gateway);qtbot.addWidget(window);window.resize(600,540)
    window.navigate("stage",{"world_id":"rain-harbor"});window.show()
    return gateway,window,window.stack.currentWidget()


@pytest.mark.parametrize("skip", [False, True])
def test_worldbuilding_only_then_explicit_observation_and_authorized_interaction(qtbot, tmp_path, skip):
    from copy import deepcopy
    class Interpreter:
        kind = None
        def __init__(self):
            self.calls = []
        def understand_candidates(self, request, *, candidates):
            self.calls.append(candidates)
            if self.kind is None:
                return PlayerInputAssessment(InputUnderstandingStatus.OBSERVE, "inspect", "read current observation", None)
            candidate = next(item for item in candidates if item.kind == self.kind)
            return PlayerInputAssessment(InputUnderstandingStatus.ACTION, "interact", candidate.supported_methods[0], candidate.handle)
    interpreter = Interpreter()
    gateway, window, page = stage(qtbot, tmp_path, interpreter)
    try:
        context = gateway._active.runtime.context
        player = context.player_session.player_id
        history = context.event_history.get_events()
        state = deepcopy((dict(context.world_state.environment), dict(context.world_state.locations)))
        expected = [item.content for item in gateway._active.output.messages_for(player)]
        visible = gateway._active.player_service._current_visible_environment()
        assert expected and visible
        assert page.opening._text == gateway.catalog.package("rain-harbor").opening
        assert not page.findChildren(QLabel, "actionEffectEntry")
        if skip:
            page.opening.skip_button.click()
        else:
            qtbot.waitUntil(lambda: page.opening._finished, timeout=15000)
        assert page.opening.text_label.text() == page.opening._text
        assert not page.findChildren(QLabel, "actionEffectEntry")
        assert not page._initial_queue
        assert not gateway.read_display()
        assert context.event_history.get_events() == history
        page.input_area.setPlainText("观察周围")
        page.submit.click()
        qtbot.waitUntil(page.submit.isEnabled, timeout=5000)
        request_id = page._pending_request
        assert gateway.input_status(request_id).outcome_status == "observed"
        labels = page.findChildren(QLabel, "actionEffectEntry")
        assert [item.text() for item in labels] == expected
        assert {item.kind for item in interpreter.calls[0]} >= {"door", "passage"}
        assert gateway._active.player_service._current_visible_environment() == visible
        assert context.event_history.get_events() == history
        assert (dict(context.world_state.environment), dict(context.world_state.locations)) == state
        deliveries = gateway._active.output.observation_results_for(player)
        assert len(deliveries) == 1 and deliveries[0].request_id == request_id
        assert [item.content for item in deliveries[0].batch.messages] == expected
        page._append_display(); page._reveal_initial(); page.opening.finish()
        assert [item.text() for item in page.findChildren(QLabel, "actionEffectEntry")] == expected
        assert len(gateway._active.output.observation_results_for(player)) == 1
        def edges():
            return [item.mapTo(page, item.contentsRect().topLeft()).x() for item in [page.opening.text_label] + labels]
        qtbot.waitUntil(lambda: len(set(edges())) == 1)
        assert all(item.styleSheet() == page.opening.text_label.styleSheet() for item in labels)
        actor = context.player_session.controlled_agent_id
        origin = context.world_state.locations[actor]
        for kind, text in (("door", "打开门"), ("passage", "走进去")):
            interpreter.kind = kind
            page.input_area.setPlainText(text)
            page.submit.click()
            qtbot.waitUntil(page.submit.isEnabled, timeout=5000)
            assert gateway.input_status(page._pending_request).outcome_status == "resolved"
        assert context.world_state.locations[actor] != origin
    finally:
        window.close()



def test_scroll_follows_new_messages_but_keeps_upward_reader_position(qtbot,tmp_path):
    gateway,window,page=stage(qtbot,tmp_path)
    try:
        page._reveal_initial()
        for i in range(25):page._append_history_line(str(i)+" 长消息"*35,"testHistory")
        bar=page.history_scroll.verticalScrollBar()
        qtbot.waitUntil(lambda:bar.maximum()>200 and bar.value()==bar.maximum())
        maximum=bar.maximum();page._append_history_line("最后一条"*70,"testHistory")
        qtbot.waitUntil(lambda:bar.maximum()>maximum and bar.value()==bar.maximum())
        bar.setValue(bar.maximum()//3);position=bar.value();maximum=bar.maximum()
        selected=page.findChildren(QLabel,"testHistory")[0];selected.setSelection(0,3)
        page._append_history_line("后台新消息"*60,"testHistory")
        qtbot.waitUntil(lambda:bar.maximum()>maximum)
        assert bar.value()==position and len(selected.selectedText())==3
        bar.setValue(bar.maximum());maximum=bar.maximum()
        page._append_history_line("继续跟随"*50,"testHistory")
        qtbot.waitUntil(lambda:bar.maximum()>maximum and bar.value()==bar.maximum())
    finally:window.close()


def test_wrapped_typewriter_final_line_stays_visible_without_polling(qtbot,tmp_path):
    gateway,window,page=stage(qtbot,tmp_path)
    try:
        page.opening._text="第一段。\n\n"+"换行很长的序章。"*120
        for _ in range(650):page.opening.advance()
        page._reveal_initial()
        bar=page.history_scroll.verticalScrollBar()
        qtbot.waitUntil(lambda:bar.maximum()>0 and bar.value()==bar.maximum())
        assert not page.opening.timer.isActive()
        assert "\n\n" in page.opening.text_label.text()
    finally:window.close()


def test_stale_async_preview_and_duplicate_pending_confirm_cannot_redirect(tmp_path):
    gateway=host(tmp_path)
    gate,release=Event(),Event()
    try:
        preview=gateway.prepare_removal("package","rain-harbor")
        def block():gate.set();assert release.wait(5)
        gateway._executor.submit(block)
        assert gate.wait(2)
        gateway.begin_removal(preview.token)
        with pytest.raises(RuntimeError,match="progress"):
            gateway.begin_removal(preview.token)
        with pytest.raises(RuntimeError,match="progress"):
            gateway.begin_world("rain-harbor")
        release.set()
        assert gateway._removal.result(timeout=5).state=="completed"
        assert gateway.removal_status("other-token").error_code=="operation_expired"
        assert gateway.package_hidden("rain-harbor")
    finally:release.set();gateway.close()


def test_package_settings_persist_only_visibility_without_creating_registry(qtbot,tmp_path):
    from PySide6.QtCore import QSettings
    from anchor_desktop.widgets import hidden_world_ids,save_hidden_world_ids
    QSettings.setPath(QSettings.Format.IniFormat,QSettings.Scope.UserScope,str(tmp_path/"settings"))
    save_hidden_world_ids(("rain-harbor",))
    assert hidden_world_ids()==("rain-harbor",)
    gateway=host(tmp_path,hidden_world_ids=hidden_world_ids(),package_visibility_writer=save_hidden_world_ids)
    try:
        assert gateway.list_worlds()==()
        assert gateway.catalog.package("rain-harbor").world_id=="rain-harbor"
        gateway.restore_package_visibility("rain-harbor")
        assert hidden_world_ids()==()
        assert not (tmp_path/"saves").exists()
    finally:gateway.close()


def test_hidden_package_card_refreshes_when_returning_from_management(qtbot,tmp_path):
    gateway=host(tmp_path);window=MainWindow(gateway);qtbot.addWidget(window)
    try:
        window.navigate("worlds",{})
        window.navigate("management",{})
        assert remove(gateway,gateway.prepare_removal("package","rain-harbor")).state=="completed"
        window.navigate("__back__",{})
        assert not [p for p in window.stack.currentWidget().findChildren(QPushButton) if p.text()=="查看世界  →"]
    finally:window.close()


def test_pending_save_blocks_management_without_removing_existing_slots(tmp_path,monkeypatch):
    gateway=host(tmp_path);started,release=Event(),Event()
    original=SaveManager.create_manual_save
    try:
        enter(gateway);sid=save(gateway)
        def blocked(manager,**kwargs):
            started.set();assert release.wait(5)
            return original(manager,**kwargs)
        monkeypatch.setattr(SaveManager,"create_manual_save",blocked)
        gateway.begin_save();assert started.wait(2)
        with pytest.raises(RuntimeError,match="progress"):
            gateway.prepare_removal("instance","rain-harbor")
        with pytest.raises(RuntimeError,match="progress"):
            gateway.prepare_removal("save","rain-harbor",sid)
        release.set();gateway._save.result(timeout=5)
        assert sid in {item.id for item in gateway.list_saves("rain-harbor")}
    finally:release.set();gateway.close()


def test_removal_dialog_wraps_long_details_and_escape_cancels(qtbot):
    from anchor_desktop.management import RemovalPreview
    from PySide6.QtCore import Qt
    preview = RemovalPreview("token", "save", "world-" * 40, "resource-" * 50,
        "存档名称" * 20, "删除此存档的目录记录。" * 20,
        "保留共享祖先与仍被引用的资源。" * 20, "清理失败时仍保留恢复维护信息。" * 20, True)
    dialog = ResourceRemovalDialog(None, preview)
    qtbot.addWidget(dialog)
    dialog.resize(390, 420)
    dialog.show()
    qtbot.waitUntil(dialog.isVisible)
    dialog.layout().activate()
    edges = []
    for row, expected in enumerate((preview.world_id, preview.target_id,
            preview.removed, preview.retained, preview.consequences)):
        value = dialog.details.itemAtPosition(row, 1).widget()
        assert value.text() == expected
        assert value.wordWrap()
        edges.append(value.x())
        assert value.x() + value.width() <= value.parentWidget().width()
        assert value.height() >= value.heightForWidth(value.width())
    assert len(set(edges)) == 1
    assert dialog.actions.geometry().bottom() < dialog.height()
    assert dialog.cancel.isDefault()
    assert not dialog.confirm.autoDefault()
    qtbot.keyClick(dialog, Qt.Key.Key_Escape)
    assert dialog.result() == dialog.DialogCode.Rejected


def test_opening_and_later_observation_text_share_metrics(qtbot, tmp_path):
    gateway, window, page = stage(qtbot, tmp_path)
    try:
        page._reveal_initial()
        page._static_history_line("第一段。\n\n第二段。", "actionEffectEntry")
        text = page.findChildren(QLabel, "actionEffectEntry")[0]
        opening = page.opening.text_label
        assert text.styleSheet() == opening.styleSheet()
        assert text.contentsMargins() == opening.contentsMargins()
        assert text.font() == opening.font()
        assert text.alignment() == opening.alignment()
        assert text.text() == "第一段。\n\n第二段。"
        assert text.textInteractionFlags() & Qt.TextInteractionFlag.TextSelectableByMouse
    finally:
        window.close()


def test_restored_stage_does_not_replay_startup_scene_or_generate_observations(qtbot, tmp_path):
    gateway = host(tmp_path)
    window = MainWindow(gateway)
    qtbot.addWidget(window)
    try:
        enter(gateway)
        save_id = save(gateway)
        gateway.leave_world()
        gateway.begin_restore("rain-harbor", save_id)
        gateway._entry.result(timeout=5)
        assert gateway.entry_status().state == "ready"
        session = gateway._active
        before = session.runtime.context.event_history.get_events()
        visible = session.player_service._current_visible_environment()
        assert visible
        window.navigate("stage", {"world_id": "rain-harbor", "save_id": save_id})
        window.show()
        page = window.stack.currentWidget()
        assert page.opening is None
        assert not page.findChildren(QLabel, "actionEffectEntry")
        assert session.runtime.context.event_history.get_events() == before
        assert session.player_service._current_visible_environment() == visible
        assert gateway.read_display() == ()
    finally:
        window.close()


def test_management_does_not_advertise_unlisted_fixture_without_resources(tmp_path):
    gateway = host(tmp_path)
    try:
        assert [item.world_id for item in gateway.management_worlds()] == ["rain-harbor"]
        assert gateway.list_worlds()[0].title == "灰域之外"
        gateway.begin_world("clockwork-library")
        gateway._entry.result(timeout=5)
        assert gateway.entry_status().state == "ready"
        compatibility = next(item for item in gateway.management_worlds() if item.world_id == "clockwork-library")
        assert compatibility.title == "历史存档（兼容）"
        assert all(item.world_id != "clockwork-library" for item in gateway.list_worlds())
        gateway.leave_world()
        assert [item.world_id for item in gateway.management_worlds()] == ["rain-harbor"]
    finally:
        gateway.close()


def test_unverified_compatibility_catalog_keeps_its_recovery_entry(tmp_path):
    gateway = host(tmp_path)
    root = tmp_path / "saves" / "clockwork-library"
    root.mkdir(parents=True)
    (root / "catalog.json").write_text("not a valid signed catalog", encoding="utf-8")
    before = tree(root)
    try:
        assert "clockwork-library" in {item.world_id for item in gateway.management_worlds()}
        with pytest.raises((ValueError, SaveError)):
            gateway.list_saves("clockwork-library")
        assert tree(root) == before
        assert all(item.world_id != "clockwork-library" for item in gateway.list_worlds())
    finally:
        gateway.close()


@pytest.mark.parametrize("settlement", ["pending", "saved", "committed", "raised", "cancelled"])
def test_f1_removal_uses_exact_save_handoff_and_terminal_evidence(tmp_path, monkeypatch, settlement):
    from concurrent.futures import Future
    from anchor_desktop.management import RemovalPreview
    from types import SimpleNamespace
    from cognitive_world.runtime.save_manager import SaveCommittedError, SaveKind, SaveMetadata

    gateway = host(tmp_path)
    world_id = "rain-harbor"
    gateway._active = SimpleNamespace(package=SimpleNamespace(world_id=world_id))
    preview = RemovalPreview("f1-plan", "instance", world_id, "session", "", "", "", "", True)
    selection = (preview, (), gateway._active)
    gateway._removal_plans[preview.token] = selection
    metadata = SaveMetadata("save", "timeline", SaveKind.MANUAL, 0, "session", 0,
                            "snapshot", "digest", None, None, None, (), ())
    failure = (
        SaveCommittedError("save", "publication", "pending")
        if settlement == "committed" else OSError("save effect unknown")
    )
    reads = []

    class ObservedFuture(Future):
        def result(self, timeout=None):
            assert not gateway._lock._is_owned()
            result = super().result(timeout)
            reads.append(result)
            return result

    saved = ObservedFuture()
    removal = Future()
    submissions = []

    def submit(work):
        assert not gateway._lock._is_owned()
        submissions.append(work)
        if len(submissions) == 1:
            assert gateway._save is None
            with pytest.raises(RuntimeError, match="save_or_restore_in_progress"):
                gateway.begin_removal(preview.token)
            assert gateway._removal_plans[preview.token] is selection
            assert gateway._removal_token is None and len(submissions) == 1
            return saved
        return removal

    monkeypatch.setattr(gateway._executor, "submit", submit)
    try:
        gateway.begin_save()
        if settlement == "saved":
            saved.set_result(metadata)
        elif settlement in {"committed", "raised"}:
            saved.set_exception(failure)
        elif settlement == "cancelled":
            assert saved.cancel()
        if settlement in {"pending", "raised"}:
            with pytest.raises(RuntimeError, match="save_or_restore_in_progress"):
                gateway.begin_removal(preview.token)
            assert gateway._removal_plans[preview.token] is selection
            assert len(submissions) == 1
        else:
            gateway.begin_removal(preview.token)
            assert len(submissions) == 2 and gateway._removal is removal
            assert preview.token not in gateway._removal_plans
        stage = next(op for op in gateway._operation_history if op.scope.kind == "save").stages["submit"]
        assert stage.result is saved and stage.outcome == "RETURNED"
        if settlement == "saved":
            assert reads and all(item is metadata for item in reads)
        if settlement == "committed":
            assert saved.exception() is failure
            assert gateway.save_status().error_code == "maintenance_pending"
    finally:
        gateway._executor.shutdown(wait=True)


@pytest.mark.parametrize("settlement", ["completed", "completed_cleanup_pending", "failed",
                                        "raised", "cancelled", "unknown_acceptance"])
def test_f1_save_and_input_observe_precise_removal_evidence(tmp_path, monkeypatch, settlement):
    from concurrent.futures import Future
    from anchor_desktop.management import RemovalPreview
    from types import SimpleNamespace
    from anchor_desktop.management import RemovalStatus
    from anchor_desktop.model_warmup import ModelWarmupStatus

    gateway = host(tmp_path)
    world_id = "rain-harbor"
    session = SimpleNamespace(package=SimpleNamespace(world_id=world_id))
    binding = SimpleNamespace(session_id="session")
    session.runtime = SimpleNamespace(context=SimpleNamespace(player_session=binding))
    inputs, warmups = [], []
    handle = object()
    session.player_tasks = SimpleNamespace(submit_input=lambda request: inputs.append(request) or handle)
    gateway._active = session
    gateway._warmup = SimpleNamespace(start=lambda provider: warmups.append(provider),
                                      status=lambda: ModelWarmupStatus("ready"))
    preview = RemovalPreview("f1-plan", "instance", world_id, "session", "", "", "", "", True)
    gateway._removal_plans[preview.token] = (preview, (), session)
    removed = Future()
    submissions = []
    failure = OSError("removal disposition unknown")

    def submit(work):
        assert not gateway._lock._is_owned()
        submissions.append(work)
        if len(submissions) == 1:
            assert gateway._removal is None
            for invoke in (gateway.begin_save, lambda: gateway.submit_input("draft")):
                with pytest.raises(RuntimeError, match="management_operation_in_progress"):
                    invoke()
            assert len(submissions) == 1 and warmups == inputs == []
            if settlement == "unknown_acceptance":
                raise failure
            return removed
        return Future()

    monkeypatch.setattr(gateway._executor, "submit", submit)
    try:
        if settlement == "unknown_acceptance":
            with pytest.raises(OSError) as caught:
                gateway.begin_removal(preview.token)
            assert caught.value is failure
        else:
            gateway.begin_removal(preview.token)
            if settlement == "cancelled":
                assert removed.cancel()
            elif settlement == "raised":
                removed.set_exception(failure)
            else:
                removed.set_result(RemovalStatus(settlement))
        assert preview.token not in gateway._removal_plans
        assert gateway._removal_token == preview.token
        if settlement in {"completed", "completed_cleanup_pending", "cancelled"}:
            request_id = gateway.submit_input("draft")
            assert gateway._handles[request_id] is handle and len(inputs) == len(warmups) == 1
            gateway.begin_save()
            assert len(submissions) == 2
        else:
            for invoke in (gateway.begin_save, lambda: gateway.submit_input("draft")):
                with pytest.raises(RuntimeError, match="management_operation_in_progress"):
                    invoke()
            assert len(submissions) == 1 and warmups == inputs == []
        stage = next(op for op in gateway._operation_history if op.scope.kind == "removal_submit").stages["submit"]
        assert stage.outcome == ("UNKNOWN" if settlement == "unknown_acceptance" else "RETURNED")
        if settlement == "unknown_acceptance":
            assert stage.failure is failure and stage.traceback is not None
        else:
            assert stage.result is removed
        if settlement == "completed_cleanup_pending":
            assert gateway.removal_status(preview.token).state == "completed_cleanup_pending"
    finally:
        gateway._executor.shutdown(wait=True)


def test_f1_removal_can_invalidate_save_reservation_before_stage_entry(tmp_path, monkeypatch):
    from concurrent.futures import Future
    from types import SimpleNamespace
    from anchor_desktop.management import RemovalPreview

    gateway = host(tmp_path)
    gateway._active = SimpleNamespace(package=SimpleNamespace(world_id="rain-harbor"))
    preview = RemovalPreview("f1-plan", "instance", "rain-harbor", "session", "", "", "", "", True)
    gateway._removal_plans[preview.token] = (preview, (), gateway._active)
    removal = Future()
    submitted = []
    run_stage = gateway._run_stage

    def submit(work):
        submitted.append(work)
        return removal

    def interleave(claim, name, effect, **kwargs):
        if claim.scope.kind == "save" and name == "submit":
            assert claim.state == "RESERVED"
            gateway.begin_removal(preview.token)
            assert gateway._removal is removal and not removal.done()
        return run_stage(claim, name, effect, **kwargs)

    monkeypatch.setattr(gateway._executor, "submit", submit)
    monkeypatch.setattr(gateway, "_run_stage", interleave)
    try:
        with pytest.raises(RuntimeError, match="management_operation_in_progress"):
            gateway.begin_save()
        save = next(op for op in gateway._operation_history if op.scope.kind == "save")
        assert save.stages["submit"].state == "NOT_ENTERED" and not save.stages["submit"].invoked
        assert gateway._save is None and len(submitted) == 1
        assert preview.token not in gateway._removal_plans
    finally:
        gateway._executor.shutdown(wait=True)


@pytest.mark.parametrize("previous_success", [True, False], ids=["previous-completed", "no-previous-future"])
def test_stale_removal_rejection_never_exposes_previous_removal_result(tmp_path, monkeypatch, previous_success):
    from concurrent.futures import ThreadPoolExecutor
    from anchor_desktop.management import RemovalStatus, _RemovalSelectionChanged

    gateway = host(tmp_path)
    rejected_before_publication, resume = Event(), Event()
    try:
        previous = previous_claim = previous_token = None
        if previous_success:
            enter(gateway)
            earlier = gateway.prepare_removal("instance", "rain-harbor")
            assert remove(gateway, earlier) == RemovalStatus("completed")
            previous_token, previous = earlier.token, gateway._removal
            previous_claim, = (claim for claim in gateway._operation_history
                               if claim.scope.kind == "removal_submit")
            assert previous_claim.stages["submit"].result is previous
        else:
            assert gateway.removal_status() == RemovalStatus("not_started")

        first = enter(gateway)
        stale = gateway.prepare_removal("instance", "rain-harbor")
        gateway.leave_world()
        second = enter(gateway)
        assert second is not first
        submit = gateway._submit_gateway
        publish = gateway._publish_removal_result
        failure, published, executor_calls, worker_calls = [], [], [], []

        def pause_rejection(claim, work, **kwargs):
            try:
                return submit(claim, work, **kwargs)
            except _RemovalSelectionChanged as error:
                failure.append((claim, error))
                rejected_before_publication.set()
                assert resume.wait(5)
                raise

        def record_publication(claim, future):
            published.append((claim, future))
            return publish(claim, future)

        with monkeypatch.context() as patches:
            patches.setattr(gateway, "_submit_gateway", pause_rejection)
            patches.setattr(gateway, "_publish_removal_result", record_publication)
            patches.setattr(gateway._executor, "submit", lambda *args: executor_calls.append(args))
            patches.setattr(gateway, "_run_removal", lambda *args: worker_calls.append(args))
            with ThreadPoolExecutor(max_workers=1) as observer:
                request = observer.submit(gateway.begin_removal, stale.token)
                try:
                    assert rejected_before_publication.wait(5)
                    assert stale.token not in gateway._removal_plans
                    assert gateway._removal is previous and published == []
                    assert gateway.removal_status(stale.token) == RemovalStatus("running")
                    if previous_success:
                        assert previous.result() == RemovalStatus("completed")
                        assert gateway.removal_status(previous_token).error_code == "operation_expired"
                finally:
                    resume.set()
                assert request.result(timeout=5) is None

            assert gateway.removal_status(stale.token) == RemovalStatus(
                "failed", "selection_or_dependencies_changed",
            )
            with pytest.raises(KeyError):
                gateway.begin_removal(stale.token)
            (claim, error), = failure
            stage = claim.stages["submit"]
            assert stage.state == "NOT_ENTERED" and not stage.invoked
            assert stage.result is gateway._removal and stage.failure is error
            assert stage.traceback is not None
            assert published == [(claim, stage.result)] and gateway._removal is not previous
            assert executor_calls == worker_calls == []
            assert gateway._active is second and not second.runtime.write_fence.frozen
            if previous_success:
                assert previous_claim.stages["submit"].result is previous
                assert previous.result() == RemovalStatus("completed")
    finally:
        gateway.close()



def test_removal_cutoff_is_observable_after_exact_claim_finalization(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from anchor_desktop.engine import FeatureUnavailable
    from anchor_desktop.management import RemovalStatus

    gateway = host(tmp_path)
    before_submit, resume_submit = Event(), Event()
    before_finalize, resume_finalize = Event(), Event()
    executor_calls, worker_calls, finalizations = [], [], []
    try:
        session = enter(gateway)
        preview = gateway.prepare_removal("instance", "rain-harbor")
        submit_gateway = gateway._submit_gateway
        finish_claim = gateway._finish_claim

        def pause_submit(claim, work, **kwargs):
            before_submit.set()
            assert resume_submit.wait(5)
            return submit_gateway(claim, work, **kwargs)

        def pause_finalize(claim, error=None):
            if claim.scope.kind == "removal_submit":
                finalizations.append((claim, error, error.__traceback__))
                before_finalize.set()
                assert resume_finalize.wait(5)
            return finish_claim(claim, error)

        monkeypatch.setattr(gateway, "_submit_gateway", pause_submit)
        monkeypatch.setattr(gateway, "_finish_claim", pause_finalize)
        monkeypatch.setattr(gateway._executor, "submit", lambda *args: executor_calls.append(args))
        monkeypatch.setattr(gateway, "_run_removal", lambda *args: worker_calls.append(args))

        with ThreadPoolExecutor(max_workers=1) as pool:
            request = pool.submit(gateway.begin_removal, preview.token)
            try:
                assert before_submit.wait(5)
                claim, future = gateway._removal_observation
                assert future is None and preview.token not in gateway._removal_plans
                assert gateway.removal_status(preview.token) == RemovalStatus("running")
                with pytest.raises(BlockingIOError, match="collided"):
                    gateway.close()
                resume_submit.set()
                assert before_finalize.wait(5)
                assert gateway._removal_observation == (claim, None)
                assert claim in gateway._claims and claim.state == "ENTERED"
                assert claim.stages["submit"].state == "NOT_ENTERED"
                assert gateway.removal_status(preview.token) == RemovalStatus("running")
            finally:
                resume_submit.set()
                resume_finalize.set()
            with pytest.raises(FeatureUnavailable, match="^host_closed$") as caught:
                request.result(timeout=5)

        assert gateway._removal_observation == (claim, None) and gateway._removal is None
        assert claim.state == "FAILED" and claim not in gateway._claims
        assert finalizations == [(claim, caught.value, claim.traceback)]
        assert claim.failure is caught.value and claim.traceback is not None
        stage = claim.stages["submit"]
        assert stage.state == stage.outcome == "NOT_ENTERED"
        assert not stage.invoked and not stage.handoff_target and stage.result is None
        assert executor_calls == worker_calls == []
        assert gateway._active is session and not session.runtime.write_fence.frozen
        assert gateway.removal_status(preview.token) == RemovalStatus("failed", "host_closed")
    finally:
        resume_submit.set()
        resume_finalize.set()
        if not gateway._closed:
            gateway.close()
        else:
            gateway._executor.shutdown(wait=True)


@pytest.mark.parametrize("previous_success", [False, True], ids=["without-previous", "with-previous"])
def test_pre_submit_eligibility_failure_has_stable_status_until_token_replaced(
    tmp_path, monkeypatch, previous_success,
):
    from anchor_desktop import management

    gateway = host(tmp_path)
    try:
        previous = previous_claim = None
        if previous_success:
            enter(gateway)
            earlier = gateway.prepare_removal("instance", "rain-harbor")
            assert remove(gateway, earlier) == management.RemovalStatus("completed")
            previous = gateway._removal
            previous_claim, = (claim for claim in gateway._operation_history
                               if claim.scope.kind == "removal_submit")
        session = enter(gateway)
        preview = gateway.prepare_removal("instance", "rain-harbor")
        failure = RuntimeError("private eligibility details")
        enter_stage = gateway._enter_stage_locked
        rejected, executor_calls, worker_calls = [], [], []

        def reject_eligibility():
            rejected.append(failure)
            raise failure

        def enter_with_rejection(claim, name, **kwargs):
            if claim.scope.kind == "removal_submit" and name == "submit":
                assert gateway._removal_observation == (claim, None)
                kwargs["validate"] = reject_eligibility
            return enter_stage(claim, name, **kwargs)

        def unexpected_future():
            pytest.fail("Claim-backed observation must not construct a Future")

        with monkeypatch.context() as patches:
            patches.setattr(gateway, "_enter_stage_locked", enter_with_rejection)
            patches.setattr(gateway._executor, "submit", lambda *args: executor_calls.append(args))
            patches.setattr(gateway, "_run_removal", lambda *args: worker_calls.append(args))
            patches.setattr(management, "Future", unexpected_future)
            with pytest.raises(RuntimeError) as caught:
                gateway.begin_removal(preview.token)
            claim, future = gateway._removal_observation
            stage = claim.stages["submit"]
            traceback = claim.traceback
            assert caught.value is claim.failure is failure and traceback is not None
            assert claim.state == "FAILED" and claim not in gateway._claims
            assert stage.state == stage.outcome == "NOT_ENTERED"
            assert not stage.invoked and not stage.handoff_target and stage.result is None
            assert future is None and gateway._removal is previous
            evidence = (vars(claim).copy(), vars(stage).copy())
            for _ in range(3):
                assert gateway.removal_status(preview.token) == management.RemovalStatus(
                    "failed", "removal_rejected",
                )
            assert (vars(claim), vars(stage)) == evidence
            assert rejected == [failure] and executor_calls == worker_calls == []
            assert gateway._active is session and not session.runtime.write_fence.frozen

        newer = gateway.prepare_removal("instance", "rain-harbor")
        assert remove(gateway, newer) == management.RemovalStatus("completed")
        assert gateway.removal_status(preview.token) == management.RemovalStatus("failed", "operation_expired")
        assert gateway.removal_status(newer.token) == management.RemovalStatus("completed")
        assert claim in gateway._operation_history
        assert claim.failure is failure and claim.traceback is traceback and stage.result is None
        if previous_success:
            assert previous_claim.stages["submit"].result is previous
            assert previous.result() == management.RemovalStatus("completed")
    finally:
        gateway.close()


@pytest.mark.parametrize("publication_failure", [False, True], ids=["executor-raises", "publish-raises"])
def test_removal_with_entered_submit_and_unpublished_future_stays_unresolved(
    tmp_path, monkeypatch, publication_failure,
):
    from concurrent.futures import Future
    from anchor_desktop.management import RemovalStatus

    gateway = host(tmp_path)
    try:
        enter(gateway)
        preview = gateway.prepare_removal("instance", "rain-harbor")
        failure = RuntimeError("submission boundary is uncertain")
        returned = Future()
        calls = []

        def executor_submit(work):
            calls.append(work)
            if not publication_failure:
                raise failure
            return returned

        def reject_publication(claim, future):
            assert claim.stages["submit"].result is future is returned
            raise failure

        monkeypatch.setattr(gateway._executor, "submit", executor_submit)
        if publication_failure:
            monkeypatch.setattr(gateway, "_publish_removal_result", reject_publication)
        with pytest.raises(RuntimeError) as caught:
            gateway.begin_removal(preview.token)

        claim, future = gateway._removal_observation
        stage = claim.stages["submit"]
        assert caught.value is claim.failure is failure and claim.traceback is not None
        assert claim.state == "FAILED" and claim not in gateway._claims
        assert stage.invoked and stage.handoff_target and stage.outcome == "UNKNOWN"
        assert future is None and gateway._removal is None and len(calls) == 1
        if publication_failure:
            assert stage.state == "OUTCOME_PENDING" and stage.result is returned
            assert stage.publication_failure == (failure, claim.traceback)
        else:
            assert stage.state == "OUTCOME_PUBLISHED" and stage.result is None
            assert stage.failure is failure and stage.traceback is claim.traceback
        assert gateway.removal_status(preview.token) == RemovalStatus("running")
    finally:
        gateway.close()


def test_p46a_removal_residue_does_not_block_eligible_management(tmp_path, monkeypatch):
    gateway = host(tmp_path)
    preview = gateway.prepare_removal("package", "rain-harbor")
    primary = RuntimeError("removal claim installation")
    secondary = RuntimeError("removal index retirement")
    faults = []
    effects = []
    write = gateway._visibility_writer

    def write_visibility(values):
        effects.append(tuple(values))
        if write is not None:
            return write(values)

    class InterruptedIndex(list):
        def append(self, claim):
            super().append(claim)
            if claim.scope.kind == "removal_submit" and not faults:
                faults.append(claim)
                raise primary

        def remove(self, claim):
            if faults and claim is faults[0]:
                raise secondary
            super().remove(claim)

    monkeypatch.setattr(gateway, "_visibility_writer", write_visibility)
    gateway._claims = InterruptedIndex()
    try:
        with pytest.raises(RuntimeError) as caught:
            gateway.begin_removal(preview.token)
        failed, = faults
        assert caught.value is failed.failure is primary
        assert failed.traceback is not None
        assert failed.traceback.tb_frame.f_code is gateway._reserve_locked.__func__.__code__
        assert failed.installation_cleanup_failure[0] is secondary
        assert failed.installation_cleanup_failure[1] is not None
        assert failed in gateway._claims and not failed.installed
        with pytest.raises(PermissionError):
            gateway._run_stage(failed, "consume", lambda: effects.append("replayed"))
        assert not effects

        with gateway._lock:
            gateway._require_no_removal_locked(lambda: None)
        selection = gateway._removal_plans[preview.token]
        with gateway._operation(
            "removal_submit", (preview.token, selection), ("removal",), ("consume", "submit"),
        ):
            with gateway._lock, pytest.raises(RuntimeError, match="management_operation_in_progress"):
                gateway._require_no_removal_locked(lambda: None)
            with pytest.raises(RuntimeError, match="management_operation_in_progress"):
                gateway.begin_removal(preview.token)
        assert not effects

        assert remove(gateway, preview).state == "completed"
        assert effects == [("rain-harbor",)]
        gateway.close()
        with pytest.raises(RuntimeError, match="host_closed"):
            gateway.begin_removal(preview.token)
        assert effects == [("rain-harbor",)] and gateway._closed
        assert failed in gateway._operation_history
    finally:
        gateway._executor.shutdown(wait=True, cancel_futures=True)
