"""Authored openings and synthetic provider startup never acquire world authority."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from threading import Event

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from anchor_desktop.product_gateway import DesktopProductGateway
from anchor_desktop import model_warmup
from anchor_desktop.model_warmup import LocalModelWarmup, ModelNotReady
from anchor_desktop.world_packages import WorldPackageCatalog
from cognitive_world.core.persistence import HmacPersistenceTrust
from cognitive_world.player.input_understanding import (
    OllamaPlayerInputUnderstandingProvider, InputUnderstandingStatus, PlayerInputAssessment,
)

PACKAGES = Path(__file__).parents[1] / "src" / "anchor_desktop" / "worlds"


@pytest.fixture
def local_model(monkeypatch):
    monkeypatch.setattr(model_warmup, "_JOBS", {})
    return OllamaPlayerInputUnderstandingProvider("http://127.0.0.1:11434/v1", "opening-test", 1.0)


def completed_response(content="WARMUP_PRIVATE_RESPONSE"):
    return json.dumps({"choices": [{"message": {"content": content},
                                    "finish_reason": "stop"}]}).encode()


def gateway(tmp_path, provider):
    return DesktopProductGateway(PACKAGES, saves_root=tmp_path / "saves",
                                 trust_supplier=lambda: HmacPersistenceTrust(b"opening-test-key" * 4),
                                 input_understanding_provider=provider)


def enter(host, *, restoring=None):
    if restoring is None:
        host.begin_world("rain-harbor")
    else:
        host.begin_restore("rain-harbor", restoring)
    host._entry.result(timeout=5)
    assert host.entry_status().state == "ready"
    return host._active.runtime.context


@pytest.mark.parametrize("entry", ["detail", "save_init", "save_refresh"])
def test_p42_sync_listing_page_paths_deny_inspection_after_cutoff(qtbot, tmp_path, monkeypatch, entry):
    from anchor_desktop.models import SaveSlot
    from anchor_desktop.navigation import Route
    from anchor_desktop.pages import SaveListPage, WorldDetailPage
    from cognitive_world.runtime.save_manager import SaveManager
    from types import SimpleNamespace

    host = gateway(tmp_path, object())
    root = host._saves_root / "rain-harbor"
    root.mkdir(parents=True)
    (root / "catalog.json").write_text("{}", encoding="utf-8")
    calls = []
    monkeypatch.setattr(host, "begin_save_listing", None)
    monkeypatch.setattr(host, "_trust_supplier", lambda: calls.append("trust"))
    monkeypatch.setattr(SaveManager, "inspect_verified_saves", lambda *a, **kw: (
        calls.append("inspect"), (SimpleNamespace(save_id="save-a", created_at="now"),),
    )[1])
    if entry == "detail":
        def show():
            widget = WorldDetailPage(host, Route("world", {"world_id": "rain-harbor"}))
            qtbot.addWidget(widget)
    elif entry == "save_init":
        def show():
            widget = SaveListPage(host, Route("saves", {"world_id": "rain-harbor"}))
            qtbot.addWidget(widget)
    else:
        widget = SaveListPage(host, Route("saves", {
            "world_id": "rain-harbor", "slots": (SaveSlot("save-a", "rain-harbor", "A", "now", 1),),
        }))
        qtbot.addWidget(widget)
        show = widget.refresh_saves

    show()
    assert calls == ["trust", "inspect"]
    host.close()
    show()
    assert calls == ["trust", "inspect"]
    assert host._listing is None


def test_world_opening_is_package_data_not_installed_cognition_or_model_context(tmp_path):
    package = WorldPackageCatalog(PACKAGES).package("rain-harbor")
    manifest = json.loads((PACKAGES / "rain-harbor" / "manifest.json").read_text(encoding="utf-8"))
    assert package.opening == manifest["opening"]
    assert "这里有一个名字：灰域。" in package.opening
    assert all(name in package.opening for name in ("灵诡", "孽生", "无因", "恒序", "血戮"))
    host = gateway(tmp_path, object())
    try:
        context = enter(host)
        before = context.event_history.get_events()
        assert host.take_opening() == package.opening
        assert host.take_opening() == ""
        assert context.event_history.get_events() == before
        assert all(item.kind == "fact" for item in host.read_display())
        assert host._active.memory_store.get_all_memories() == ()
        assert len(host._active.cognition.beliefs) == 0
    finally:
        host.close()


def test_old_manifest_remains_supported_and_new_fields_are_bounded(tmp_path):
    import shutil
    folder = tmp_path / "rain-harbor"
    shutil.copytree(PACKAGES / "rain-harbor", folder)
    path = folder / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    for field in ("opening", "english_title", "listed"):
        manifest.pop(field, None)
    path.write_text(json.dumps(manifest), encoding="utf-8")
    assert WorldPackageCatalog(tmp_path).package("rain-harbor").opening == ""
    for field, value in (("listed", "false"), ("opening", "x" * 2001), ("model_context", "unapproved")):
        path.write_text(json.dumps({**manifest, field: value}), encoding="utf-8")
        with pytest.raises(ValueError):
            WorldPackageCatalog(tmp_path)


def test_warmup_does_not_block_entry_or_touch_history_or_accept_early_input(tmp_path, local_model, monkeypatch):
    started, release = Event(), Event()
    calls = []
    def post(url, body, **kwargs):
        calls.append(json.loads(body))
        started.set()
        assert release.wait(5)
        return completed_response()
    monkeypatch.setattr(model_warmup, "_post_loopback_json", post)
    host = gateway(tmp_path, local_model)
    try:
        context = enter(host)
        assert started.wait(2)
        assert host.model_status().state == "warming"
        assert host.take_opening()
        before = (context.event_history.get_events(), dict(context.world_state.locations),
                  dict(context.world_state.environment))
        initial_display = host.read_display()
        with pytest.raises(ModelNotReady, match="warming"):
            host.submit_input("PRIVATE_PLAYER_INPUT")
        assert not host._handles
        release.set()
        assert host._warmup._job.result(timeout=3).state == "ready"
        assert (context.event_history.get_events(), dict(context.world_state.locations),
                dict(context.world_state.environment)) == before
        assert host.read_display() == ()
        assert all("WARMUP_PRIVATE_RESPONSE" not in entry.text for entry in initial_display)
        assert calls == [{"model": local_model.model, "messages": [{"role": "user", "content": "Reply with OK."}],
                          "temperature": 0, "max_tokens": 8, "stream": False}]
    finally:
        release.set()
        host.close()


def test_concurrent_world_initializations_share_one_model_warmup(tmp_path, local_model, monkeypatch):
    started, release = Event(), Event()
    calls = []
    def post(*args, **kwargs):
        calls.append(1)
        started.set()
        assert release.wait(5)
        return completed_response()
    monkeypatch.setattr(model_warmup, "_post_loopback_json", post)
    hosts = [gateway(tmp_path / str(i), local_model) for i in range(2)]
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            contexts = list(pool.map(enter, hosts))
        assert started.wait(2)
        assert hosts[0]._warmup._job is hosts[1]._warmup._job
        assert all(host.model_status().state == "warming" for host in hosts)
        assert len(calls) == 1
        before = [context.event_history.get_events() for context in contexts]
        hosts[0].close()
        assert hosts[0].model_status().state == "closed"
        release.set()
        assert hosts[1]._warmup._job.result(timeout=3).state == "ready"
        assert [context.event_history.get_events() for context in contexts] == before
        assert len(calls) == 1
    finally:
        release.set()
        for host in hosts:
            host.close()


@pytest.mark.parametrize("failure", [TimeoutError("private"), ConnectionError("private"), b"not-json",
                                    b'{"choices":[{"message":{"content":"OK"},"finish_reason":null}]}'])
def test_failed_warmup_needs_explicit_retry_but_world_and_opening_work(tmp_path, local_model, monkeypatch, failure):
    calls = []
    def post(*args, **kwargs):
        calls.append(1)
        if len(calls) > 1:
            return completed_response()
        if isinstance(failure, Exception):
            raise failure
        return failure
    monkeypatch.setattr(model_warmup, "_post_loopback_json", post)
    host = gateway(tmp_path, local_model)
    try:
        context = enter(host)
        assert host._warmup._job.result(timeout=3).state == "failed"
        assert host.take_opening()
        before = context.event_history.get_events()
        with pytest.raises(ModelNotReady, match="failed"):
            host.submit_input("private player text")
        for _ in range(4):
            assert host.model_status().state == "failed"
        assert len(calls) == 1
        host.leave_world()
        context = enter(host)
        assert host.model_status().state == "failed"
        assert len(calls) == 1
        before = context.event_history.get_events()
        host.retry_model_warmup()
        assert host._warmup._job.result(timeout=3).state == "ready"
        assert len(calls) == 2
        assert context.event_history.get_events() == before
    finally:
        host.close()


def test_warmup_uses_captured_configured_provider_and_requires_inference(monkeypatch):
    monkeypatch.setattr(model_warmup, "_JOBS", {})
    monkeypatch.setenv("COGNITIVEWORLD_INPUT_UNDERSTANDING_PROVIDER", "ollama")
    monkeypatch.setenv("COGNITIVEWORLD_OLLAMA_MODEL", "configured-model")
    monkeypatch.setenv("COGNITIVEWORLD_OLLAMA_BASE_URL", "http://127.0.0.1:12345/v1")
    monkeypatch.setenv("COGNITIVEWORLD_INPUT_UNDERSTANDING_TIMEOUT", "0.75")
    calls = []
    def post(url, body, **kwargs):
        calls.append((url, json.loads(body), kwargs))
        return completed_response()
    monkeypatch.setattr(model_warmup, "_post_loopback_json", post)
    warmup = LocalModelWarmup()
    warmup.start()
    assert warmup._job.result(timeout=3).state == "ready"
    assert calls[0][0] == "http://127.0.0.1:12345/v1"
    assert calls[0][1]["model"] == "configured-model"
    assert calls[0][2]["timeout_seconds"] == 0.75
    warmup.close()


def test_unconfigured_or_other_provider_does_not_warmup(monkeypatch):
    monkeypatch.delenv("COGNITIVEWORLD_INPUT_UNDERSTANDING_PROVIDER", raising=False)
    monkeypatch.setattr(model_warmup, "_post_loopback_json", lambda *args, **kwargs: pytest.fail("no inference"))
    warmup = LocalModelWarmup()
    warmup.start()
    assert warmup.status().state == "not_configured"
    warmup.start(object())
    assert warmup.status().state == "not_required"
    warmup.close()


def test_restore_keeps_old_save_identity_without_opening_and_new_session_replays(tmp_path):
    host = gateway(tmp_path, object())
    package = host.catalog.package("rain-harbor")
    # A pre-rebrand package has the same durable world/scenario/role identities.
    old_locations = tuple(replace(item, description={"pier": "雨港码头", "station": "港口观测站"}[item.template_id])
                          for item in package.proposal.locations)
    host.catalog._packages["rain-harbor"] = replace(package, title="雨港观测站", opening="",
                                                   proposal=replace(package.proposal, locations=old_locations))
    try:
        context = enter(host)
        actor = context.player_session.controlled_agent_id
        timeline = context.event_history.timeline_id
        location = context.world_state.locations[actor]
        host.begin_save()
        host._save.result(timeout=5)
        save_id = host.save_status().save_id
        host.leave_world()
        host.catalog._packages["rain-harbor"] = package
        context = enter(host, restoring=save_id)
        assert context.event_history.timeline_id == timeline
        assert context.player_session.controlled_agent_id == actor
        assert context.world_state.locations[actor] == location
        assert host.take_opening() == ""
        assert host.catalog.package("rain-harbor").title == "灰域之外"
        host.leave_world()
        enter(host)
        assert host.take_opening() == package.opening
        assert host.take_opening() == ""
    finally:
        host.close()


def test_typewriter_completion_skip_and_timer_responsiveness(qtbot):
    from anchor_desktop.widgets import TypewriterOpening
    from PySide6.QtCore import QTimer
    widget = TypewriterOpening("序章\n\n" + "这是未确证的设定叙述。" * 8)
    qtbot.addWidget(widget)
    widget.show()
    initial = widget.text_label.text()
    heartbeat = []
    QTimer.singleShot(0, lambda: heartbeat.append(True))
    qtbot.waitUntil(lambda: bool(heartbeat) and len(widget.text_label.text()) > len(initial))
    assert widget.text_label.text() != widget._text
    widget.skip_button.click()
    assert widget.text_label.text() == widget._text
    assert not widget.timer.isActive()
    assert widget.skip_button.isHidden()
    short = TypewriterOpening("短序章")
    qtbot.addWidget(short)
    qtbot.waitUntil(lambda: not short.timer.isActive())
    assert short.text_label.text() == "短序章"


def test_qt_stage_keeps_early_input_then_commits_once(qtbot, tmp_path, local_model, monkeypatch):
    from anchor_desktop.app import MainWindow
    started, release = Event(), Event()
    def post(*args, **kwargs):
        started.set()
        assert release.wait(5)
        return completed_response()
    interpreted = []
    def understand(self, request, *, candidates):
        interpreted.append(request.text)
        door = next(item for item in candidates if item.kind == "door")
        return PlayerInputAssessment(InputUnderstandingStatus.ACTION, "open door",
                                     door.supported_methods[0], door.handle)
    monkeypatch.setattr(model_warmup, "_post_loopback_json", post)
    monkeypatch.setattr(OllamaPlayerInputUnderstandingProvider, "understand_candidates", understand)
    host = gateway(tmp_path, local_model)
    window = MainWindow(host)
    qtbot.addWidget(window)
    try:
        window.navigate("world_detail", {"world_id": "rain-harbor"})
        window.stack.currentWidget().entry_button.click()
        qtbot.waitUntil(lambda: window.navigation.current.page == "stage", timeout=5000)
        assert started.wait(2)
        stage = window.stack.currentWidget()
        assert stage.opening is not None and stage.opening.timer.isActive()
        context = host._active.runtime.context
        before = context.event_history.get_events()
        stage.input_area.setPlainText("打开门")
        stage.submit.click()
        assert stage.input_area.toPlainText() == "打开门"
        assert "输入已保留" in stage.response.text()
        assert not host._handles and not interpreted
        assert context.event_history.get_events() == before
        stage.opening.skip_button.click()
        assert stage.opening.text_label.text() == host.catalog.package("rain-harbor").opening
        release.set()
        qtbot.waitUntil(lambda: host.model_status().state == "ready")
        stage.submit.click()
        stage.submit_action()  # A second submit cannot enqueue while the first is active.
        qtbot.waitUntil(lambda: bool(host._handles) and stage.submit.isEnabled(), timeout=5000)
        assert interpreted == ["打开门"]
        assert host.input_status(stage._pending_request).outcome_status == "resolved"
        opening, closing = context.event_history.get_events()[len(before):]
        assert len(host._handles) == 1
        assert opening == host._active.player_service._requests[stage._pending_request][1]
        assert opening.has_trusted_source("resolution") and closing.has_trusted_source("resolution")
        assert opening.changes[1]["actor_id"] == context.player_session.controlled_agent_id
        assert closing.changes[1]["actor_id"] == host._active.player_service._reaction_target[2].agent_id
        assert opening.changes[1]["state"].is_open and not closing.changes[1]["state"].is_open
        assert closing.changes[1]["expected"] == opening.changes[1]["state"]
        batch, = context.agent_scheduler.responsibility_evidence().batches
        assert batch.items[0].downstream_event == closing
        assert stage.input_area.toPlainText() == ""
        assert not any("WARMUP_PRIVATE_RESPONSE" in item.text for item in host.read_display())
    finally:
        release.set()
        window.close()


def test_qt_world_selection_has_one_new_world_and_keeps_legacy_save_restore(qtbot, tmp_path):
    from anchor_desktop.app import MainWindow
    from PySide6.QtWidgets import QPushButton
    host = gateway(tmp_path, object())
    host.begin_world("clockwork-library")
    host._entry.result(timeout=5)
    assert host.entry_status().state == "ready"
    host.begin_save()
    host._save.result(timeout=5)
    host.leave_world()
    window = MainWindow(host)
    qtbot.addWidget(window)
    try:
        window.navigate("worlds", {})
        page = window.stack.currentWidget()
        cards = [item for item in page.findChildren(QPushButton) if item.text() == "查看世界  →"]
        assert len(cards) == 1
        assert host.list_worlds()[0].title == "灰域之外"
        assert not any(item.text().startswith("恢复旧版") for item in page.findChildren(QPushButton))
        next(item for item in page.findChildren(QPushButton) if item.text() == "管理世界与存档").click()
        manage = window.stack.currentWidget()
        compatibility_index = manage.worlds.findData("clockwork-library")
        assert compatibility_index >= 0
        assert manage.worlds.itemText(compatibility_index) == "历史存档（兼容）"
        manage.worlds.setCurrentIndex(compatibility_index)
        next(item for item in manage.findChildren(QPushButton) if item.text().startswith("查看／恢复")).click()
        assert window.navigation.current.page == "saves"
        saves = window.stack.currentWidget()
        from PySide6.QtWidgets import QLabel
        assert not any("钟楼" in item.text() for item in saves.findChildren(QLabel))
        assert saves.list.count() == 1
        saves.list.setCurrentRow(0)
        saves.restore_button.click()
        qtbot.waitUntil(lambda: window.navigation.current.page == "stage", timeout=5000)
        assert host._active.package.world_id == "clockwork-library"
        assert window.stack.currentWidget().opening is None
        from PySide6.QtWidgets import QToolButton
        assert not window.stack.currentWidget().findChildren(QToolButton, "openingSkip")
    finally:
        window.close()


def test_shared_model_views_follow_an_explicit_retry(local_model, monkeypatch):
    calls = []
    def post(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            raise ConnectionError("unavailable")
        return completed_response()
    monkeypatch.setattr(model_warmup, "_post_loopback_json", post)
    first, second = LocalModelWarmup(), LocalModelWarmup()
    first.start(local_model)
    assert first._job.result(timeout=3).state == "failed"
    second.start(local_model)
    assert second.status().state == "failed"
    original_job, original_key = second._job, second._key
    from cognitive_world.runtime.creation_custody import CreationAttempt
    from test_creation_custody import _historical_warmup_subscription
    attempt = CreationAttempt("observer", ("new",))
    _historical_warmup_subscription(second, attempt, original_job)
    subscriptions = second.subscriptions
    resources = attempt.resources
    evidence = (attempt.execution_evidence, attempt.resource_evidence)
    first.start(local_model, retry=True)
    assert first._job.result(timeout=3).state == "ready"
    for _ in range(3):
        assert second.status().state == "ready"
    assert second._job is original_job
    assert second._key is original_key
    assert second.subscriptions == subscriptions
    assert all(item.readiness_adopted is None for item in subscriptions)
    assert attempt.resources == resources
    assert (attempt.execution_evidence, attempt.resource_evidence) == evidence
    assert len(calls) == 2
    first.close()
    second.close()


def test_skip_overlay_is_accessible_responsive_and_preserves_input_focus(qtbot):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QLineEdit, QVBoxLayout, QWidget
    from anchor_desktop.widgets import TypewriterOpening, apply_dark_theme

    window = QWidget()
    qtbot.addWidget(window)
    apply_dark_theme(window)
    layout = QVBoxLayout(window)
    opening = TypewriterOpening("正文换行与段落。" * 1000, heading="", start=False)
    entry = QLineEdit()
    layout.addWidget(opening)
    layout.addWidget(entry)
    window.show()
    window.activateWindow()
    entry.setFocus()
    qtbot.waitUntil(entry.hasFocus)
    assert opening.skip_button.isHidden()
    opening.start()
    button = opening.skip_button
    assert button.text() == "" and button.icon().isNull()
    assert button.toolTip() == button.accessibleName() == "跳过动画"
    assert button.focusPolicy() == Qt.FocusPolicy.NoFocus
    assert opening.layout().indexOf(button) == -1
    assert entry.hasFocus()
    assert button.isVisible()

    for width in (560, 120, 80, 360):
        opening.setFixedWidth(width)
        opening._cursor = 300
        opening.advance()
        opening.layout().activate()
        qtbot.waitUntil(lambda: button.x() == opening.width() - button.width() - 4)
        assert button.y() == 4
        assert opening.rect().contains(button.geometry())
        assert not button.geometry().intersects(opening.text_label.geometry())
        assert entry.hasFocus()

    with qtbot.waitSignal(opening.finished):
        qtbot.mouseClick(button, Qt.MouseButton.LeftButton)
    assert entry.hasFocus()
    assert opening.text_label.text() == opening._text
    assert button.isHidden()
    assert not opening.timer.isActive()
    opening.start()
    assert button.isHidden()


def test_skip_control_hides_on_natural_completion(qtbot):
    from anchor_desktop.widgets import TypewriterOpening

    opening = TypewriterOpening("短篇序章", start=False)
    qtbot.addWidget(opening)
    opening.show()
    opening.start()
    assert opening.skip_button.isVisible()
    qtbot.waitUntil(lambda: opening._finished)
    assert opening.text_label.text() == "短篇序章"
    assert opening.skip_button.isHidden()


@pytest.mark.parametrize("state", ["idle", "hover", "pressed", "checked", "focus"])
def test_custom_skip_pixels_are_monochrome_and_background_transparent(qtbot, state):
    from PySide6.QtCore import QPoint, Qt
    from anchor_desktop.widgets import OpeningSkipButton, TypewriterOpening, apply_dark_theme
    opening = TypewriterOpening("Narrative " * 1000)
    qtbot.addWidget(opening)
    apply_dark_theme(opening)
    # Even a conflicting platform-like button background cannot enter paintEvent.
    opening.setStyleSheet(opening.styleSheet() + "QToolButton { background:#0066ff; }")
    opening.resize(400, 160)
    opening.show()
    button = opening.skip_button
    assert isinstance(button, OpeningSkipButton)
    assert button.text() == "" and button.icon().isNull()
    qtbot.mouseMove(opening, QPoint(1, 100))
    qtbot.waitUntil(lambda: not button.underMouse())
    if state in {"hover", "pressed"}:
        qtbot.mouseMove(button, QPoint(14, 14))
        qtbot.waitUntil(button.underMouse)
    if state == "pressed":
        qtbot.mousePress(button, Qt.MouseButton.LeftButton)
        assert button.isDown()
    if state == "checked":
        button.setCheckable(True)
        button.setChecked(True)
    if state == "focus":
        button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        opening.activateWindow()
        button.setFocus()
        qtbot.waitUntil(button.hasFocus)
    image = button.grab().toImage()
    scale = image.devicePixelRatio()
    opaque = 0
    for x in range(image.width()):
        for y in range(image.height()):
            color = image.pixelColor(x, y)
            if color.alpha():
                assert max(color.red(), color.green(), color.blue()) - min(color.red(), color.green(), color.blue()) <= 1
                opaque += 1
            # The area between the outline and symbol must never be filled.
            lx, ly = x / scale, y / scale
            if 3 <= lx < 25 and (3 <= ly < 7 or 22 <= ly < 25):
                assert color.alpha() == 0
            if state == "idle" and not (4 <= lx < 24 and 7 <= ly < 21):
                assert color.alpha() == 0
    assert opaque > 40
    for x in (7, 14, 22):  # Sample interiors, not fractional-scale antialiased edges.
        assert image.pixelColor(int(x * scale), int(14 * scale)).alpha() == 255
    assert image.pixelColor(0, 0).alpha() == 0
    if state == "pressed":
        qtbot.mouseRelease(button, Qt.MouseButton.LeftButton)



def test_skip_does_not_inherit_narrative_text_selection(qtbot):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QToolButton
    from anchor_desktop.widgets import TypewriterOpening, apply_dark_theme
    opening = TypewriterOpening("Selectable narrative " * 100, start=False)
    qtbot.addWidget(opening)
    apply_dark_theme(opening)
    opening.resize(440, 160)
    opening.show()
    opening.start()
    button = opening.skip_button
    assert isinstance(button, QToolButton)
    assert not button.isCheckable()
    assert not hasattr(button, "textInteractionFlags")
    assert button.focusPolicy() == Qt.FocusPolicy.NoFocus
    before = button.grab().toImage()
    opening.text_label.setSelection(0, 2)
    assert opening.text_label.selectedText() == opening.text_label.text()[:2]
    assert button.grab().toImage() == before
    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)
    assert opening.text_label.text() == opening._text
    assert button.isHidden()
    opening.text_label.setSelection(0, 10)
    assert opening.text_label.selectedText() == opening._text[:10]
    assert opening.text_label.textInteractionFlags() & Qt.TextInteractionFlag.TextSelectableByMouse


def test_custom_skip_click_finishes_once(qtbot):
    from PySide6.QtCore import Qt
    from anchor_desktop.widgets import TypewriterOpening
    opening = TypewriterOpening("Remaining narrative " * 100)
    qtbot.addWidget(opening)
    opening.show()
    finished, requested = [], []
    opening.finished.connect(lambda: finished.append(True))
    opening.skip_requested.connect(lambda: requested.append(True))
    qtbot.mouseClick(opening.skip_button, Qt.MouseButton.LeftButton)
    opening.finish()
    assert finished == requested == [True]
    assert opening.text_label.text() == opening._text
    assert not opening.timer.isActive()
    assert opening.skip_button.isHidden()


def test_f2_page_failure_after_opening_consume_cannot_redeliver(qtbot, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QWidget
    from anchor_desktop.navigation import Route
    from anchor_desktop.pages import StagePage

    host = gateway(tmp_path, object())
    parent = QWidget()
    qtbot.addWidget(parent)
    failure = RuntimeError("opening widget construction")
    received = []

    def fail_widget(page, text, *args, **kwargs):
        received.append(text)
        raise failure

    try:
        enter(host)
        operation = host._entry_operation
        opening = host.catalog.package("rain-harbor").opening
        monkeypatch.setattr(StagePage, "_animated_entry", fail_widget)
        with pytest.raises(RuntimeError) as caught:
            StagePage(host, Route("stage", {"world_id": "rain-harbor"}), parent)
        assert caught.value is failure
        assert received == [opening]
        assert operation.disposition.opening_consumed
        assert host.take_opening() == ""
        assert host.take_opening() == ""
        assert host.entry_status().state == "ready"  # Gateway publication still stands.
        assert not parent.isVisible()
        from PySide6.QtCore import QCoreApplication
        from anchor_desktop.app import _CreationExitBoundary

        app = QCoreApplication.instance()
        boundary = _CreationExitBoundary(app, host)
        try:
            before = host._close_snapshot()
            _, missing, _ = boundary._collect_exit_evidence("UNRESOLVED")
            assert any(item.reason == "opening_presentation_unproved" for item in missing)
            assert host._close_snapshot() == before
            assert boundary.request() is False
            assert boundary.exit_assessment.state == "BLOCKED"
        finally:
            app.removeEventFilter(boundary)
    finally:
        host.close()


def test_p43_opening_mount_failure_records_no_presentation(qtbot, tmp_path, monkeypatch):
    from PySide6.QtCore import QCoreApplication
    from anchor_desktop.app import MainWindow, _CreationExitBoundary

    host = gateway(tmp_path, object())
    app = QCoreApplication.instance()
    boundary = _CreationExitBoundary(app, host)
    window = MainWindow(host, exit_boundary=boundary)
    qtbot.addWidget(window)
    failure = RuntimeError("mount failed")

    def fail_mount(page):
        raise failure

    try:
        enter(host)
        monkeypatch.setattr(window.stack, "addWidget", fail_mount)
        with pytest.raises(RuntimeError) as caught:
            window.navigate("stage", {"world_id": "rain-harbor"})
        assert caught.value is failure
        assert host._entry_operation.disposition.opening_consumed
        before = host.lifecycle_evidence()
        _, missing, _ = boundary._collect_exit_evidence("UNRESOLVED")
        assert any(item.reason == "opening_presentation_unproved" for item in missing)
        assert host.lifecycle_evidence() == before
        assert host.take_opening() == ""
        assert boundary.request() is False
        assert boundary.exit_assessment.state != "READY"
    finally:
        app.removeEventFilter(boundary)
        host.close()


@pytest.fixture
def p413_stage(qtbot, tmp_path):
    from anchor_desktop.app import MainWindow

    host = gateway(tmp_path, object())
    window = MainWindow(host)
    qtbot.addWidget(window)
    try:
        enter(host)
        yield host, window
    finally:
        host.close()


def _p413_open(window):
    window.navigate("stage", {"world_id": "rain-harbor"})
    page = window.stack.currentWidget()
    page.opening.timer.stop()
    return page


@pytest.mark.parametrize("mode", ["short", "finish", "skip", "early_input"])
def test_p413_opening_requires_all_four_facts(p413_stage, monkeypatch, mode):
    from anchor_desktop.widgets import TypewriterOpening

    host, window = p413_stage
    operation = host._entry_operation
    if mode == "short":
        operation.disposition.publication["opening_prepare"].result = "序"
        host._opening_pending = "序"
    before_mount = []
    add_widget = window.stack.addWidget

    def mount(page):
        before_mount.append(page.delivery_evidence().items[0])
        return add_widget(page)

    monkeypatch.setattr(window.stack, "addWidget", mount)
    page = _p413_open(window)
    assert isinstance(page.opening, TypewriterOpening)
    assert before_mount[0].received and not before_mount[0].mounted
    assert before_mount[0].content_ready == (mode == "short")
    assert before_mount[0].state != "DELIVERED_TO_PAGE"
    if mode != "short":
        assert page.delivery_evidence().items[0].state == "COMPONENT_CREATED"
    if mode == "finish":
        page.opening.finish()
    elif mode == "skip":
        page.opening.skip_button.click()
    elif mode == "early_input":
        monkeypatch.setattr(host, "submit_input", lambda text: "input")
        page.input_area.setPlainText("查看周围")
        page.submit_action()
        page._task_timer.stop()
    evidence = window.delivery_evidence()[0]
    item = evidence.items[0]
    assert item.state == "DELIVERED_TO_PAGE"
    assert item.received and item.content_ready and item.mounted and item.selected
    assert item.read.page is evidence.page and item.read.binding.operation == id(operation)
    assert item.read.binding.session == id(host._active)
    assert item.read.binding.attempt == operation.disposition.attempt.attempt_id
    assert item.presentation == item.user_confirmation == "UNKNOWN"
    assert page.opening.text_label.text() == page.opening._text
    assert host.take_opening() == ""
    assert host.delivery_evidence().reads[-1].outcome == "ALREADY_CONSUMED"
    page.opening.finish()
    assert window.delivery_evidence()[0] == evidence
    assert all(r.state == "SKIPPED_STARTUP" for r in evidence.items[1:])


def test_p413_full_write_failure_cannot_use_finished_flag(p413_stage, monkeypatch):
    _, window = p413_stage
    page = _p413_open(window)
    error = RuntimeError("write failed")
    writes = []

    def fail(text):
        writes.append(text)
        raise error

    monkeypatch.setattr(page.opening.text_label, "setText", fail)
    with pytest.raises(RuntimeError) as caught:
        page.opening.finish()
    assert caught.value is error and page.opening._finished
    item = window.delivery_evidence()[0].items[0]
    assert item.state == "FAILED" and item.failure[0] is error
    assert item.failure[1] is not None and not item.content_ready
    page.opening.finish()
    assert writes == [page.opening._text]


@pytest.mark.parametrize("site", ["widget", "construction", "mount", "select", "wrong_page"])
def test_p413_failed_stage_preserves_its_own_history(p413_stage, monkeypatch, site):
    from anchor_desktop.pages import StagePage

    host, window = p413_stage
    failure = RuntimeError(site)
    calls = []

    def fail(*args, **kwargs):
        calls.append(site)
        raise failure

    if site == "widget":
        monkeypatch.setattr(StagePage, "_animated_entry", fail)
    elif site == "construction":
        # Scope injection to this host. Other pages may have a pending model timer.
        monkeypatch.setattr(host, "model_status", fail)
    elif site == "mount":
        def fail_mount(page):
            page.opening.timer.stop()
            fail()

        monkeypatch.setattr(window.stack, "addWidget", fail_mount)
    elif site == "select":
        def fail_select(page):
            page.opening.timer.stop()
            fail()

        monkeypatch.setattr(window.stack, "setCurrentWidget", fail_select)
    else:
        monkeypatch.setattr(window.stack, "setCurrentWidget", lambda page: None)
    if site == "wrong_page":
        window.navigate("stage", {"world_id": "rain-harbor"})
        page = window._widgets[id(window.navigation.current)]
        page.opening.finish()
    else:
        with pytest.raises(RuntimeError) as caught:
            window.navigate("stage", {"world_id": "rain-harbor"})
        assert caught.value is failure and calls == [site]
    history = window.delivery_evidence()[0]
    assert history.items[0].received
    assert history.items[0].state != "DELIVERED_TO_PAGE"
    assert host.take_opening() == ""
    assert ("MOUNTED" in [name for name, _ in history.events]) == (site in {"select", "wrong_page"})
    if site != "wrong_page":
        errors = [e for _, e in history.events if e]
        assert errors[0][0] is failure and errors[0][1] is not None


def test_p413_hidden_page_finishes_then_returns_without_redelivery(p413_stage):
    host, window = p413_stage
    page = _p413_open(window)
    reads = host.delivery_evidence().reads
    window.toggle_archive()
    page.opening.finish()
    evidence = window.delivery_evidence()[0]
    assert evidence.items[0].state == "CONTENT_READY" and not evidence.items[0].selected
    window.toggle_archive()
    assert window.stack.currentWidget() is page
    assert window.delivery_evidence()[0].items[0].state == "DELIVERED_TO_PAGE"
    assert host.delivery_evidence().reads == reads


@pytest.mark.parametrize("completed", [False, True])
def test_p413_removal_and_destruction_preserve_history(p413_stage, completed):
    from PySide6.QtCore import QCoreApplication, QEvent

    host, window = p413_stage
    page = _p413_open(window)
    if completed:
        page.opening.finish()
    window.navigate("__reset_worlds__", {})
    history = window.delivery_evidence()[0]
    assert "REMOVED" in [name for name, _ in history.events]
    assert history.events[-1][0] == "DELETE_REQUESTED"
    page.opening.finish()
    QCoreApplication.sendPostedEvents(page, QEvent.Type.DeferredDelete)
    history = window.delivery_evidence()[0]
    assert history.events[-1][0] == "DESTROYED"
    assert history.items[0].state == ("DELIVERED_TO_PAGE" if completed else "INTERRUPTED")
    assert host.take_opening() == ""
    assert window.delivery_evidence()[0] == history


def test_p413_old_page_cannot_consume_new_session_or_claim_its_receipt(p413_stage):
    host, window = p413_stage
    old = _p413_open(window)
    first = old.delivery_evidence().items[0]
    host.leave_world()
    enter(host)
    assert old._append_display() == ()
    assert old.delivery_evidence().reads[-1].outcome == "CONFLICT"
    assert host._display_counts == (0, 0, 0, 0, 0)
    new = _p413_open(window)
    new.opening.finish()
    old.opening.finish()
    old_history, new_history = window.delivery_evidence()
    assert old_history.items[0].read is first.read
    assert old_history.items[0].state == "CONTENT_READY"
    assert new_history.items[0].state == "DELIVERED_TO_PAGE"
    assert old_history.page is not new_history.page
    assert first.read.binding.output is not new_history.items[0].read.binding.output
    assert len(host.delivery_evidence().outputs) == 2


def test_p413_record_failure_keeps_original_write_failure(p413_stage, monkeypatch):
    _, window = p413_stage
    page = _p413_open(window)
    primary = RuntimeError("text")
    secondary = RuntimeError("receipt")

    def fail(*args):
        raise primary

    def fail_receipt(*args):
        raise secondary

    monkeypatch.setattr(page.opening.text_label, "setText", fail)
    monkeypatch.setattr(page._delivery, "_publish", fail_receipt)
    with pytest.raises(RuntimeError) as caught:
        page.opening.finish()
    assert caught.value is primary
    evidence = window.delivery_evidence()[0]
    assert evidence.items[0].state == "UNKNOWN"
    assert evidence.items[0].failure[0] is primary
    assert evidence.recording_failures[0][1] is secondary


def test_p413_reselection_revalidates_component_and_does_not_trust_old_text(p413_stage):
    _, window = p413_stage
    page = _p413_open(window)
    window.toggle_archive()
    page.opening.finish()
    assert page.delivery_evidence().items[0].content_ready
    page.opening.text_label.setText("changed")
    window.toggle_archive()
    assert page.delivery_evidence().items[0].state == "CONFLICT"


def test_p413_late_callback_cannot_substitute_another_component(p413_stage):
    _, window = p413_stage
    page = _p413_open(window)
    original = page.opening
    replacement = page._animated_entry(original._text, "replacement")
    replacement.finish()
    original._delivery_write(replacement, None)
    assert page.delivery_evidence().items[0].state == "CONFLICT"
    original.finish()
    assert page.delivery_evidence().items[0].state == "CONFLICT"


def test_p413_absent_opening_requires_explicit_publication(tmp_path):
    host = gateway(tmp_path, object())
    package = host.catalog.package("rain-harbor")
    host.catalog._packages["rain-harbor"] = replace(package, opening="")
    try:
        assert host.take_opening() == ""
        enter(host)
        assert host.take_opening() == ""
        first, second = host.delivery_evidence().reads
        assert first.outcome == "UNAVAILABLE" and first.reason == "NOT_READY"
        assert second.outcome == "NOT_APPLICABLE" and not second.items
        assert not host._entry_operation.disposition.opening_consumed
        host.begin_save()
        host._save.result(timeout=5)
        save_id = host.save_status().save_id
        host.leave_world()
        host.catalog._packages["rain-harbor"] = package
        enter(host, restoring=save_id)
        assert host.take_opening() == ""
        restored = host.delivery_evidence().reads[-1]
        assert restored.outcome == "NOT_APPLICABLE" and not restored.items
        assert restored.binding.session != second.binding.session
    finally:
        host.close()


def test_p413_generation_sampling_failure_keeps_startup_and_marks_unknown(p413_stage, monkeypatch):
    host, window = p413_stage
    fence = host._active.runtime.write_fence

    def unavailable(instance):
        assert not host._lock.held_by_current_thread()
        raise RuntimeError("generation unavailable")

    with monkeypatch.context() as patch:
        patch.setattr(type(fence), "restore_generation", property(unavailable))
        page = _p413_open(window)
        page.opening.finish()
    history = window.delivery_evidence()[0]
    assert history.items[0].received and history.items[0].content_ready
    assert history.items[0].state == "UNKNOWN"
    assert history.items[0].read.binding.generation is None
    assert host.take_opening() == ""
    assert all(item.state != "DELIVERED_TO_PAGE" for item in history.items)


def test_p413_late_writes_keep_original_item_and_component_after_destruction(p413_stage):
    from PySide6.QtCore import QCoreApplication, QEvent
    from cognitive_world.core.no_result import NoResultReason, _issue_no_result_state

    host, window = p413_stage
    for request_id in ("aside-1", "aside-2"):
        state = _issue_no_result_state(request_id, NoResultReason.UNRESOLVED_ATTEMPT, "b" * 64)
        host._active.player_service.presentation.publish_narrative_fallback(state, "还需要更多线索。")
    page = _p413_open(window)
    original = page.delivery_evidence()
    items = [r for r in original.items if r.item.kind in {"opening", "narrative"}]
    assert [r.state for r in items] == ["COMPONENT_CREATED", "QUEUED", "QUEUED"]
    window.navigate("__reset_worlds__", {})
    page.opening.skip_button.click()
    page.opening._delivery_write(page.opening, None)
    QCoreApplication.sendPostedEvents(page, QEvent.Type.DeferredDelete)

    history = window.delivery_evidence()[0]
    assert history.page is original.page and len(history.late_writes) == 3
    assert [event.item.kind for event in history.late_writes] == ["opening", "narrative", "narrative"]
    assert [event.item.source.request_id for event in history.late_writes[1:]] == ["aside-1", "aside-2"]
    assert len({event.component for event in history.late_writes}) == 3
    for event, prior in zip(history.late_writes, items, strict=True):
        assert event.read_identity is prior.read.identity and event.item is prior.item
        retained = next(item for item in history.items if item.item is event.item)
        assert event.component is retained.component
        assert event.outcome == "RETURNED" and event.failure is None
        assert history.events[event.sequence][0] == "LATE_WRITE"
        assert retained.state == "INTERRUPTED" and not retained.selected
    assert [event.sequence for event in history.late_writes] == sorted(
        event.sequence for event in history.late_writes
    )
    assert history.events[-1][0] == "DESTROYED"
    assert host.take_opening() == ""


def test_p413_late_write_failure_keeps_primary_and_never_confirms_page(p413_stage, monkeypatch):
    _, window = p413_stage
    page = _p413_open(window)
    item = page.delivery_evidence().items[0]
    window.navigate("__reset_worlds__", {})
    error = RuntimeError("late text failure")
    calls = []

    def fail(text):
        calls.append(text)
        raise error

    monkeypatch.setattr(page.opening.text_label, "setText", fail)
    with pytest.raises(RuntimeError) as caught:
        page.opening.finish()
    assert caught.value is error
    page.opening.finish()
    history = window.delivery_evidence()[0]
    late, = history.late_writes
    assert late.read_identity is item.read.identity and late.component is item.component and late.item is item.item
    assert late.outcome == "FAILED" and late.failure[0] is error and late.failure[1] is not None
    assert history.items[0].state != "DELIVERED_TO_PAGE" and calls == [page.opening._text]


@pytest.mark.parametrize("partial", [False, True])
def test_p413_receipt_failure_preserves_confirmed_full_write(p413_stage, monkeypatch, partial):
    host, window = p413_stage
    page = _p413_open(window)
    original = page._delivery._publish
    error = RuntimeError("content receipt failed")
    writes = []

    def publish(index, item):
        if item.state == "CONTENT_READY":
            writes.append(item)
            if partial:
                original(index, item)
            raise error
        original(index, item)

    monkeypatch.setattr(page._delivery, "_publish", publish)
    page.opening.finish()
    history = window.delivery_evidence()[0]
    item = history.items[0]
    assert len(writes) == 1 and item.component is writes[0].component
    assert page.opening.text_label.text() == page.opening._text
    assert page.action_effect_history.indexOf(page.opening) >= 0
    assert window.stack.currentWidget() is page
    assert item.state == "UNKNOWN" and item.received and item.content_ready
    assert not item.mounted and not item.selected
    assert history.recording_failures[0][1] is error and history.recording_failures[0][2] is not None
    window.toggle_archive()
    window.toggle_archive()
    assert window.delivery_evidence()[0].items[0] == item
    assert host.take_opening() == "" and len(writes) == 1


@pytest.mark.parametrize("case", ["E01", "E02", "E03", "E04", "E05"])
def test_p418_opening_path(p413_stage, monkeypatch, case):
    from PySide6.QtCore import QCoreApplication, QEvent
    from anchor_desktop.pages import StagePage

    host, window = p413_stage
    if case == "E01":
        def fail(*args, **kwargs):
            raise RuntimeError("construction")

        monkeypatch.setattr(StagePage, "_animated_entry", fail)
        with pytest.raises(RuntimeError, match="construction"):
            _p413_open(window)
    else:
        page = _p413_open(window)
        if case in ("E02", "E03"):
            if case == "E03":
                page.opening.finish()
            window.navigate("__reset_worlds__", {})
            QCoreApplication.sendPostedEvents(page, QEvent.Type.DeferredDelete)
        elif case == "E04":
            window.toggle_archive()
            page.opening.finish()
        else:
            page._delivery.removed()
    before = host.delivery_evidence().reads
    receipt = window.delivery_evidence()[0].items[0]
    if case == "E05":
        read = window.delivery_evidence
        samples = []

        def late_conflict():
            if len(samples) == 1:
                page._delivery.content_written(0, object(), "other")
            samples.append(read())
            return samples[-1]

        monkeypatch.setattr(window, "delivery_evidence", late_conflict)
    row, = [r for r in window._responsibility_diagnostics().rows
            if r.domain == "page_path" and r.identity[0] == "S6"]
    assert row.identity[1:] == (id(receipt.read.identity), id(receipt.item))
    assert row.original_owner is None and row.obligation_blocked == "UNKNOWN"
    if case == "E01":
        assert row.path_blocked == "UNKNOWN" and receipt.received
    elif case == "E02":
        assert row.path_blocked == "BLOCKED" and row.eligibility == "EXPIRED"
    elif case == "E03":
        assert row.path_blocked == "NOT_APPLICABLE" and row.residual == "NONE"
    elif case == "E04":
        assert row.path_blocked == "UNKNOWN" and not row.facts[2]
    else:
        assert row.validity == "CONFLICT" and "page_history" in row.stale
        assert samples[1][0].late_writes[-1].item is receipt.item
        updated, = [r for r in window._responsibility_diagnostics().rows
                    if r.domain == "page_path" and r.identity == row.identity and r.owner == row.owner]
        assert updated.facts[-1][-1][1] == "CONFLICT" and updated.validity == "CONFLICT"
    assert host._entry_operation.disposition.opening_consumed
    assert host.delivery_evidence().reads == before
