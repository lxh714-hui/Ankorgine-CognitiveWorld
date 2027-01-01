"""Confirmation-bound host management; no raw paths or Runtime objects reach UI."""
from concurrent.futures import Future
from dataclasses import dataclass
from hashlib import sha256
from uuid import uuid4

from cognitive_world.core.persistence import WindowsDpapiPersistenceTrust
from cognitive_world.runtime.save_manager import SaveManager, SaveCommittedError
from cognitive_world.content.persistence import scenario_snapshot_codec

from .engine import FeatureUnavailable


@dataclass(frozen=True)
class RemovalPreview:
    token: str
    operation: str
    world_id: str
    target_id: str
    name: str
    removed: str
    retained: str
    consequences: str
    irreversible: bool


@dataclass(frozen=True)
class RemovalStatus:
    state: str
    error_code: str | None = None


class _RemovalSelectionChanged(RuntimeError):
    pass


class ManagementMixin:
    def _init_management(self, hidden_world_ids, writer):
        self._hidden_packages = set(hidden_world_ids)
        self._visibility_writer = writer
        self._removal_plans = {}
        self._removal = None
        self._removal_token = None
        self._removal_observation = None

    def _require_no_removal_locked(self, removal):
        removal()
        if any(claim.scope.kind == "removal_submit" for claim in self._active_claims_locked()):
            raise RuntimeError("management_operation_in_progress")

    def _management_idle_locked(self, save):
        if self._closed:
            raise RuntimeError("host_closed")
        self._require_idle_slot_locked("_save", save, RuntimeError("save_or_restore_in_progress"))
        if self._entry is not None and self._active is None:
            raise RuntimeError("save_or_restore_in_progress")

    def _management_admission(self):
        save, removal = self._future_slot("_save"), self._future_slot("_removal")

        def validate():
            self._management_idle_locked(save)
            self._require_no_removal_locked(lambda: self._require_idle_slot_locked(
                "_removal", removal, RuntimeError("management_operation_in_progress"),
            ))
        return validate

    def _removal_settlement(self, world_id, *, input_session=None):
        def relevant(operation):
            _, (preview, _, selected) = operation.scope.target
            if input_session is not None:
                return preview.operation == "instance" and selected is input_session
            return preview.world_id == world_id

        return self._settlement_check(
            "_removal", "removal_submit", relevant, RuntimeError("management_operation_in_progress"),
        )

    def list_worlds(self):
        with self._lock:
            hidden = self._hidden_packages
        return tuple(world for world in super().list_worlds() if world.world_id not in hidden)

    def management_worlds(self):
        # Compatibility definitions are not sample worlds. Keep their recovery
        # entry when local resources exist, even if their catalog cannot verify.
        with self._lock:
            active = self._active
        return tuple(package.projection() for package in self.catalog._packages.values()
                     if package.listed
                     or (self._saves_root / package.world_id / "catalog.json").is_file()
                     or (active is not None and active.package.world_id == package.world_id))

    def package_hidden(self, world_id):
        self.catalog.package(world_id)
        with self._lock:
            return world_id in self._hidden_packages

    def restore_package_visibility(self, world_id):
        self.catalog.package(world_id)
        validate = self._management_admission()
        with self._operation(
            "show_package", (world_id,), ("visibility", "binding", "save"), ("visibility",),
            validate=validate,
        ) as claim:
            self._run_stage(claim, "visibility", lambda: self._set_package_hidden(world_id, False))

    def _set_package_hidden(self, world_id, hidden):
        with self._lock:
            original = self._hidden_packages
            proposed = original | {world_id} if hidden else original - {world_id}
            writer = self._visibility_writer
        if writer is not None:
            writer(tuple(sorted(proposed)))
        with self._lock:
            if self._hidden_packages is not original:
                raise RuntimeError("visibility selection changed")
            self._hidden_packages = proposed

    def _management_snapshot(self, world_id):
        with self._lock:
            active = self._active
            hidden = world_id in self._hidden_packages
        package = self.catalog.package(world_id)
        root = self._saves_root / world_id
        records, digest = (), None
        if root.exists():
            # Unlike the normal new-world trust supplier, preview never initializes a key ring.
            from .product_gateway import _local_trust
            trust = (WindowsDpapiPersistenceTrust.open() if self._trust_supplier is _local_trust
                     else self._trust_supplier())
            reader = SaveManager(root, trust=trust, codec=scenario_snapshot_codec(), _read_only=True)
            before = reader.catalog_path.read_bytes()
            records = reader.list_saves()
            if reader.catalog_path.read_bytes() != before:
                raise RuntimeError("catalog_changed")
            digest = sha256(before).hexdigest()
        binding = None if active is None else (
            active.package.world_id, active.runtime.context.event_history.timeline_id,
            active.runtime.write_fence.session_id, active.runtime.write_fence.restore_generation,
        )
        return (sha256(repr(package).encode()).hexdigest(), hidden, digest, binding), records, active

    def prepare_removal_async(self, operation, world_id, target_id=None):
        with self._operation(
            "removal_preview_submit", (operation, world_id, target_id), (), ("submit",),
            validate=self._management_admission(),
        ) as claim:
            return self._submit_gateway(claim, lambda: self._prepare_submitted_removal(claim))

    def _prepare_submitted_removal(self, parent):
        target = self._submitted_removal_target(parent, "removal_preview_submit")
        try:
            return self._prepare_removal(*target)
        except BaseException as error:
            with self._lock:
                parent.worker_failure = (error, error.__traceback__)
            raise

    def _submitted_removal_target(self, parent, kind):
        with self._lock:
            if (parent not in self._operation_history or parent.scope.kind != kind
                    or not parent.stages["submit"].invoked):
                raise PermissionError("management worker has no submission claim")
            return parent.scope.target

    def prepare_removal(self, operation, world_id, target_id=None):
        return self._prepare_removal(operation, world_id, target_id)

    def _prepare_removal(self, operation, world_id, target_id):
        with self._operation(
            "removal_preview", (operation, world_id, target_id), (), ("inspect", "publish"),
            validate=self._management_admission(),
        ) as claim:
            selection = self._run_stage(
                claim, "inspect", lambda: self._inspect_removal(operation, world_id, target_id),
            )
            preview, signature, active = selection
            validate_publication = self._management_admission()

            def publish():
                with self._lock:
                    validate_publication()
                    if self._active is not active:
                        raise RuntimeError("selection_or_dependencies_changed")
                    if signature[1] != (world_id in self._hidden_packages):
                        raise RuntimeError("selection_or_dependencies_changed")
                    self._removal_plans[preview.token] = selection

            self._run_stage(claim, "publish", publish)
        return preview

    def _inspect_removal(self, operation, world_id, target_id):
        signature, records, active = self._management_snapshot(world_id)
        package = self.catalog.package(world_id)
        if operation == "package":
            if not package.listed or signature[1] or (active is not None and active.package.world_id == world_id):
                raise RuntimeError("package_hidden_or_active")
            target_id, name = world_id, package.title
            removed = "仅从本机新世界目录隐藏此内置包；不删除任何源码文件。"
            retained = f"保留世界定义、运行实例和全部 {len(records)} 个存档及分支。"
            consequences = "管理页仍可恢复存档或恢复显示；没有用户安装包卸载器。"
            irreversible = False
        elif operation == "instance":
            if active is None or active.package.world_id != world_id:
                raise RuntimeError("no_selected_live_instance")
            actual = active.runtime.context.event_history.timeline_id
            if target_id is not None and target_id != actual:
                raise RuntimeError("stale_instance")
            target_id, name = actual, package.title + " · 当前运行实例"
            removed = "结束此运行会话并丢弃未保存进度；取消尚未提交的后台行动并冻结写入。"
            retained = f"保留世界包和全部 {len(records)} 个独立存档及其祖先、分支资源。"
            consequences = "未保存进度不可恢复。此操作不永久抹除存档中的场景实例；已进入提交的行动可先完成。"
            irreversible = True
        elif operation == "save":
            if active is not None and active.package.world_id == world_id:
                raise RuntimeError("world_is_active")
            selected = next((item for item in records if item.save_id == target_id), None)
            if selected is None:
                raise KeyError("save_not_found")
            reader = SaveManager(self._saves_root / world_id, trust=self._inspection_trust(),
                                 codec=scenario_snapshot_codec(), _read_only=True)
            if reader.manual_deletion_fingerprint(target_id) != signature[2]:
                raise RuntimeError("catalog_changed")
            name = package.title + " · 手动存档"
            removed = "删除所选保存槽；仅回收不再被其他存档、分支或 Runtime 租约引用的资源。"
            retained = f"保留世界包、运行实例以及其他 {len(records)-1} 个存档及其依赖。"
            consequences = "保存槽删除不可撤销；共享祖先或租约保护的资源可能继续保留。"
            irreversible = True
        else:
            raise ValueError("unsupported_removal")
        preview = RemovalPreview(uuid4().hex, operation, world_id, target_id, name,
                                 removed, retained, consequences, irreversible)
        return preview, signature, active

    def _inspection_trust(self):
        from .product_gateway import _local_trust
        return (WindowsDpapiPersistenceTrust.open() if self._trust_supplier is _local_trust
                else self._trust_supplier())

    def cancel_removal(self, token):
        with self._lock:
            if not self._closed:
                self._removal_plans.pop(token, None)

    def begin_removal(self, token):
        validate = self._management_admission()
        with self._lock:
            validate()
            selection = self._removal_plans[token]

        preview, _, selected = selection

        def eligibility(claim=None):
            error = RuntimeError("save_or_restore_in_progress")
            save = self._settlement_check(
                "_save", "save", lambda op: op.scope.target[0].package.world_id == preview.world_id,
                error,
            )
            removal = self._removal_settlement(preview.world_id)

            def check():
                if self._closed:
                    raise RuntimeError("host_closed")
                save()
                if self._entry is not None and self._active is None:
                    raise error
                for operation in self._operation_history:
                    if operation.scope.kind != "creation":
                        continue
                    submit = operation.stages["submit"]
                    if submit.handoff_target and (
                        operation in self._active_claims_locked() and submit.state != "OUTCOME_PUBLISHED"
                        or submit.outcome == "UNKNOWN" and operation.scope.target[1] == preview.world_id
                    ):
                        raise error
                removal()
                for operation in self._active_claims_locked():
                    if operation is claim:
                        continue
                    if operation.scope.kind == "removal_submit":
                        raise RuntimeError("management_operation_in_progress")
                    if (preview.operation == "instance" and selected is not None
                            and operation.scope.kind == "input"
                            and operation.scope.target[0] is selected
                            and operation.stages["submit"].state in {"HANDOFF_ENTERED", "OUTCOME_PENDING"}):
                        raise BlockingIOError("input_handoff_in_progress")
                if claim is None or claim.stages["consume"].outcome != "RETURNED":
                    if self._removal_plans.get(token) is not selection:
                        raise RuntimeError("selection_or_dependencies_changed")
                elif self._removal_token != token or self._removal_observation[0] is not claim:
                    raise RuntimeError("selection_or_dependencies_changed")
                elif not claim.stages["consume"].result or self._active is not selected:
                    raise _RemovalSelectionChanged("selection_or_dependencies_changed")
            return check

        def consume():
            with self._lock:
                if self._removal_plans.get(token) is not selection:
                    raise RuntimeError("selection_or_dependencies_changed")
                self._removal_plans.pop(token)
                self._removal_token = token
                self._removal_observation = (claim, None)
                return self._active is selected

        with self._operation(
            "removal_submit", (token, selection), ("removal",), ("consume", "submit"),
            validate=eligibility(),
        ) as claim:
            self._run_stage(claim, "consume", consume, validate=eligibility(claim))
            try:
                self._submit_gateway(
                    claim, lambda: self._run_removal(claim),
                    publish=lambda future: self._publish_removal_result(claim, future),
                    validate=eligibility(claim),
                )
            except _RemovalSelectionChanged as error:
                stage = claim.stages["submit"]
                if stage.state != "RESERVED":
                    raise
                rejected = Future()
                rejected.set_result(RemovalStatus("failed", "selection_or_dependencies_changed"))
                with self._lock:
                    stage.state, stage.result = "NOT_ENTERED", rejected
                    stage.failure, stage.traceback = error, error.__traceback__
                    self._publish_removal_result(claim, rejected)

    def _publish_removal_result(self, claim, future):
        with self._lock:
            observation = self._removal_observation
            if (self._removal_token != claim.scope.target[0] or observation is None
                    or observation[0] is not claim or observation[1] is not None
                    or claim.stages["submit"].result is not future):
                raise RuntimeError("removal_result_owner_changed")
            self._removal = future
            self._removal_observation = (claim, future)

    def _run_removal(self, parent):
        token, (preview, expected, selected) = self._submitted_removal_target(parent, "removal_submit")
        try:
            self._execute_removal(token, preview, expected, selected)
            return RemovalStatus("completed")
        except Exception as error:
            with self._lock:
                parent.worker_failure = (error, error.__traceback__)
            if isinstance(error, SaveCommittedError):
                return RemovalStatus("completed_cleanup_pending", "maintenance_pending")
            if isinstance(error, _RemovalSelectionChanged):
                return RemovalStatus("failed", "selection_or_dependencies_changed")
            return RemovalStatus("failed", "removal_rejected")

    def _execute_removal(self, token, preview, expected, selected):
        with self._operation("removal_inspection", (token, preview, selected), (), ("inspect",)) as claim:
            actual, _, active = self._run_stage(
                claim, "inspect", lambda: self._management_snapshot(preview.world_id),
            )
        slots = self._leave_slots()

        def validate():
            self._management_idle_locked(slots[1])
            if (token != self._removal_token or self._active is not active or active is not selected
                    or actual != expected or expected[1] != (preview.world_id in self._hidden_packages)):
                raise _RemovalSelectionChanged()

        if preview.operation == "instance":
            with self._leave_operation("remove_instance", active, slots,
                                       selection=(token, preview), validate=validate) as claim:
                self._leave_claimed(claim, active)
        else:
            with self._operation(
                "remove_" + preview.operation, (token, preview, active),
                ("visibility", "binding", "save"), ("remove",), validate=validate,
            ) as claim:
                if preview.operation == "package":
                    effect = lambda: self._set_package_hidden(preview.world_id, True)
                else:
                    def effect():
                        manager = self._save_manager(preview.world_id, self._inspection_trust())
                        manager.delete_manual_save(preview.target_id, expected_catalog_sha256=expected[2])
                self._run_stage(claim, "remove", effect)

    def removal_status(self, token=None):
        with self._lock:
            current_token = self._removal_token
            if token is not None and token != current_token:
                return RemovalStatus("failed", "operation_expired")
            observation = self._removal_observation
            if observation is None:
                return RemovalStatus("not_started")
            claim, future = observation
            if future is None:
                submit = claim.stages.get("submit")
                failure = claim.failure
                # Finalization and observation use the same lock. An unpublished
                # Future alone gives no evidence about whether submit entered.
                if (
                    claim.scope.kind == "removal_submit"
                    and claim.scope.target
                    and claim.scope.target[0] == current_token
                    and claim.state == "FAILED"
                    and claim not in self._active_claims_locked()
                    and failure is not None
                    and claim.traceback is not None
                    and submit is not None
                    and submit.state == submit.outcome == "NOT_ENTERED"
                    and not submit.invoked
                    and not submit.handoff_target
                    and submit.result is None
                    and submit.publication_failure is None
                    and claim.worker_failure is None
                ):
                    if isinstance(failure, FeatureUnavailable) and failure.args == ("host_closed",):
                        return RemovalStatus("failed", "host_closed")
                    if isinstance(failure, _RemovalSelectionChanged):
                        return RemovalStatus("failed", "selection_or_dependencies_changed")
                    return RemovalStatus("failed", "removal_rejected")
                return RemovalStatus("running")

        done = future.done()
        cancelled = done and future.cancelled()
        with self._lock:
            if current_token != self._removal_token or observation is not self._removal_observation:
                return RemovalStatus("failed", "operation_expired")
        if not done:
            return RemovalStatus("running")
        if cancelled:
            return RemovalStatus("failed", "host_closed")
        return future.result()
