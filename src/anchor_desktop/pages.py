from __future__ import annotations

from dataclasses import dataclass, replace
from weakref import ref

from PySide6.QtCore import QEvent, QTimer, Qt, Signal
from PySide6.QtWidgets import (QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QPushButton, QScrollArea,
                               QSizePolicy, QTextEdit, QVBoxLayout, QWidget, QMessageBox,
                               QDialog, QDialogButtonBox, QGridLayout)

from .widgets import ArchivePanel, TypewriterOpening, HistoryTailFollower, configure_narrative_text
from .product_gateway import (
    DesktopProductGateway, ModelNotReady, _DeliveryItem, _DeliveryRead, emit_input_diagnostic,
)


def label(text: str, object_name: str | None = None) -> QLabel:
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    if object_name:
        widget.setObjectName(object_name)
    widget.setWordWrap(True)
    widget.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
    return widget


def button(text: str, primary: bool = False) -> QPushButton:
    widget = QPushButton(text)
    if primary:
        widget.setObjectName("primary")
    return widget


class ResourceRemovalDialog(QDialog):
    """Display the detached preview; only the caller can confirm its host token."""
    def __init__(self, parent, preview):
        super().__init__(parent)
        titles = {"package": "移除世界包（隐藏内置包）", "instance": "删除当前运行实例", "save": "删除存档"}
        self.setWindowTitle(titles[preview.operation])
        self.setObjectName("resourceRemovalDialog")
        self.setStyleSheet("""
            QDialog#resourceRemovalDialog { background:#181a1d; color:#d8dcda; }
            QDialog#resourceRemovalDialog QPushButton {
                background:#30353a; color:#d8dcda; border:1px solid #454c50;
                border-radius:4px; padding:6px 12px;
            }
            QDialog#resourceRemovalDialog QPushButton:hover,
            QDialog#resourceRemovalDialog QPushButton:focus {
                background:#3b4043; border-color:#78817e;
            }
            QDialog#resourceRemovalDialog QPushButton:pressed,
            QDialog#resourceRemovalDialog QPushButton:checked { background:#292d30; }
            QDialog#resourceRemovalDialog QPushButton#confirmRemoval { border-color:#8d7975; }
        """)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 20, 24, 20)
        outer.setSpacing(16)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        body = QVBoxLayout(content)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(12)
        title = label(titles[preview.operation])
        font = title.font()
        font.setBold(True)
        title.setFont(font)
        body.addWidget(title)
        self.subject = label(preview.name)
        self.subject.setObjectName("removalSubject")
        self.subject.setMinimumWidth(0)
        self.subject.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        body.addWidget(self.subject)
        self.details = QGridLayout()
        self.details.setHorizontalSpacing(16)
        self.details.setVerticalSpacing(8)
        self.details.setColumnStretch(1, 1)
        for row, (caption, value) in enumerate((("世界 ID", preview.world_id),
                ("资源 ID", preview.target_id), ("删除范围", preview.removed),
                ("保留", preview.retained), ("影响", preview.consequences))):
            key, text = label(caption), label(value)
            key.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
            text.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
            text.setMinimumWidth(0)
            text.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
            text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.details.addWidget(key, row, 0)
            self.details.addWidget(text, row, 1)
        body.addLayout(self.details)
        self.warning = label("不可撤销：请确认已选对资源。" if preview.irreversible else "可通过管理页恢复显示。")
        body.addWidget(self.warning)
        body.addStretch()
        scroll.setWidget(content)
        outer.addWidget(scroll, 1)
        self.actions = QDialogButtonBox()
        self.confirm = self.actions.addButton("确认删除" if preview.irreversible else "确认移除", QDialogButtonBox.ButtonRole.DestructiveRole)
        self.confirm.setObjectName("confirmRemoval")
        self.confirm.setAutoDefault(False)
        self.cancel = self.actions.addButton("取消", QDialogButtonBox.ButtonRole.RejectRole)
        self.cancel.setDefault(True)
        self.cancel.setFocus()
        self.confirm.clicked.connect(self.accept)
        self.actions.rejected.connect(self.reject)
        outer.addWidget(self.actions)
        available = self.screen().availableGeometry()
        self.resize(min(560, available.width()), min(440, available.height()))


def confirm_resource_removal(parent, preview):
    return ResourceRemovalDialog(parent, preview).exec() == QDialog.DialogCode.Accepted


class Page(QWidget):
    navigate = Signal(str, dict)

    def __init__(self, gateway, route, parent=None):
        super().__init__(parent)
        self.gateway, self.route = gateway, route
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(24, 20, 24, 24)
        self.layout.setSpacing(16)
        top = QHBoxLayout()
        back = button("← 返回")
        self.back_button = back
        back.clicked.connect(lambda: self.navigate.emit("__back__", {}))
        top.addWidget(back, 0, Qt.AlignmentFlag.AlignLeft)
        top.addStretch()
        self.layout.addLayout(top)

    def request_removal(self, operation, world_id, target_id=None, *, completed=None):
        if getattr(self, "_removing", False):
            return
        try:
            future = self.gateway.prepare_removal_async(operation, world_id, target_id)
        except Exception:
            self.management_status.setText("无法准备此操作；资源未被删除。")
            return
        self._removing = True
        self.management_status.setText("正在核验所选资源与依赖……")
        timer = QTimer(self)
        self._preview_timer = timer
        def ready():
            if not future.done():
                return
            timer.stop()
            self._removing = False
            try:
                preview = future.result()
            except Exception:
                self.management_status.setText("无法准备此操作；资源或依赖可能已变化。")
                return
            self._confirm_removal_preview(preview, completed)
        timer.timeout.connect(ready)
        timer.start(80)

    def _confirm_removal_preview(self, preview, completed):
        if not confirm_resource_removal(self, preview):
            self.gateway.cancel_removal(preview.token)
            self.management_status.setText("已取消；未删除任何资源。")
            return
        try:
            self.gateway.begin_removal(preview.token)
        except Exception:
            self.management_status.setText("操作未受理；请刷新后重试。")
            return
        self._removing = True
        self.management_status.setText("正在处理所选资源……")
        timer = QTimer(self)
        self._removal_timer = timer
        def poll():
            status = self.gateway.removal_status(preview.token)
            if status.state == "running":
                return
            timer.stop()
            self._removing = False
            if status.state in {"completed", "completed_cleanup_pending"}:
                self.management_status.setText("操作已提交；部分资源清理待恢复处理。" if status.state == "completed_cleanup_pending"
                                               else "所选操作已完成。")
                if completed is not None:
                    completed()
            else:
                self.management_status.setText("操作未完成；选择或依赖可能已变化，请刷新后重试。")
        timer.timeout.connect(poll)
        timer.start(80)

    def title(self, text: str, subtitle: str | None = None):
        self.layout.addWidget(label(text, "pageTitle"))
        if subtitle:
            self.layout.addWidget(label(subtitle, "muted"))

    def go(self, page: str, **params):
        self.navigate.emit(page, params)


class HomePage(Page):
    def __init__(self, gateway, route, parent=None):
        super().__init__(gateway, route, parent)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content.setMinimumWidth(0)
        column = QVBoxLayout(content)
        column.setContentsMargins(24, 40, 24, 48)
        column.setSpacing(20)
        column.addStretch(1)
        self.brand_label = label("ANCHOR COGNITIVE WORLD", "muted")
        self.brand_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.brand_label.setMinimumHeight(self.brand_label.sizeHint().height())
        column.addWidget(self.brand_label)
        self.main_title = label("世界，从一次相遇开始。", "pageTitle")
        self.main_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        column.addWidget(self.main_title)
        self.subtitle = label("桌面客户端 · 世界内容由可信宿主提供", "muted")
        self.subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        column.addWidget(self.subtitle)
        start = button("查看可用世界", True)
        start.clicked.connect(lambda: self.go("worlds"))
        column.addWidget(start, 0, Qt.AlignmentFlag.AlignHCenter)
        column.addStretch(2)
        scroll.setWidget(content)
        self.layout.addWidget(scroll, 1)


class WorldListPage(Page):
    def __init__(self, gateway, route, parent=None):
        super().__init__(gateway, route, parent)
        self.title("选择世界", "世界是独立的叙事空间；每个世界可以拥有多个存档和分支。")
        worlds = gateway.list_worlds()
        if not worlds:
            self.layout.addWidget(label("当前没有可选的新世界；可在管理中恢复已隐藏的世界包。"
                                        if callable(getattr(gateway, "management_worlds", None)) else
                                        getattr(gateway, "status_message", "当前没有可进入的世界。"), "muted"))
        for world in worlds:
            card = QFrame()
            row = QHBoxLayout(card)
            details = QVBoxLayout()
            details.addWidget(label(world.title, "sectionTitle"))
            details.addWidget(label(world.summary, "muted"))
            row.addLayout(details, 1)
            action = button("查看世界  →")
            action.clicked.connect(lambda checked=False, wid=world.world_id: self.go("world_detail", world_id=wid))
            row.addWidget(action)
            self.layout.addWidget(card)
        if callable(getattr(gateway, "management_worlds", None)):
            manage = button("管理世界与存档")
            manage.clicked.connect(lambda: self.go("management"))
            self.layout.addWidget(manage)
        self.layout.addStretch()


class WorldDetailPage(Page):
    def __init__(self, gateway, route, parent=None):
        super().__init__(gateway, route, parent)
        world = gateway.read_world_projection(route.params["world_id"])
        self.title(world.title, world.summary)
        self.layout.addWidget(label("世界须知", "sectionTitle"))
        notice = QFrame()
        note_layout = QVBoxLayout(notice)
        note_layout.addWidget(label(world.notice))
        note_layout.addWidget(label("公开规则", "archiveHeading"))
        for rule in world.public_rules:
            note_layout.addWidget(label(f"· {rule}"))
        self.layout.addWidget(notice)
        actions = QHBoxLayout()
        saves = button("当前无可用存档")
        saves.clicked.connect(lambda: self.go("saves", world_id=world.world_id,
                                              slots=self._verified_saves))
        self.save_button = saves
        self.save_status_label = label("", "muted")
        self._verified_saves = ()
        stage = button("进入运行舞台")
        stage.setEnabled(callable(getattr(gateway, "begin_world", None)))
        stage.setToolTip("开始一个新的、经过内容校验的世界会话。" if stage.isEnabled() else "运行宿主尚未接入。")
        stage.clicked.connect(self.begin_world)
        self.entry_button = stage
        self.entry_status_label = label("", "muted")
        self.layout.addWidget(label(getattr(gateway, "status_message", ""), "muted"))
        actions.addWidget(saves)
        actions.addWidget(stage)
        self.layout.addLayout(actions)
        self.layout.addWidget(self.save_status_label)
        self.layout.addWidget(self.entry_status_label)
        self.layout.addStretch()
        self.refresh_saves()

    def refresh_saves(self):
        """Refresh on page entry/navigation, never on paint or timer ticks."""
        timer = getattr(self, "_save_listing_timer", None)
        if timer is not None:
            timer.stop()
        self._verified_saves = ()
        self.save_button.setEnabled(False)
        if callable(getattr(self.gateway, "begin_save_listing", None)):
            try:
                self._save_listing_id = self.gateway.begin_save_listing(
                    self.route.params["world_id"])
            except Exception:
                self._set_save_unavailable()
                return
            self.save_button.setText("正在核验存档")
            self.save_status_label.setText("")
            self._save_listing_timer = QTimer(self)
            self._save_listing_timer.timeout.connect(self._poll_save_listing)
            self._save_listing_timer.start(80)
            return
        try:
            records = self.gateway.list_saves(self.route.params["world_id"])
        except Exception:
            self._set_save_unavailable()
            return
        self._set_save_records(records)

    def _poll_save_listing(self):
        result = self.gateway.save_listing_status(self._save_listing_id)
        if result.state == "loading":
            return
        self._save_listing_timer.stop()
        if result.state == "ready":
            self._set_save_records(result.slots)
        else:
            self._set_save_unavailable()

    def _set_save_unavailable(self):
        self._verified_saves = ()
        self.save_button.setText("存档暂不可用")
        self.save_button.setEnabled(False)
        self.save_status_label.setText("无法核验本地存档；已有存档未被修改。")

    def _set_save_records(self, records):
        self._verified_saves = tuple(records)
        self.save_status_label.setText("")
        self.save_button.setText("选择存档" if records else "当前无可用存档")
        self.save_button.setEnabled(bool(records))

    def begin_world(self):
        try:
            self.gateway.begin_world(self.route.params["world_id"])
        except Exception:
            self.entry_status_label.setText("当前无法进入世界；没有改变世界状态。")
            return
        self.entry_button.setEnabled(False)
        self.entry_status_label.setText("正在建立世界会话……")
        self._entry_timer = QTimer(self)
        self._entry_timer.timeout.connect(self._poll_entry)
        self._entry_timer.start(80)

    def _poll_entry(self):
        status = self.gateway.entry_status()
        if status.state == "starting":
            return
        self._entry_timer.stop()
        if status.state == "ready":
            self.go("stage", world_id=self.route.params["world_id"])
        else:
            self.entry_status_label.setText("世界会话启动失败；请检查本地运行环境。")
            self.entry_button.setEnabled(True)


class SaveListPage(Page):
    def __init__(self, gateway, route, parent=None):
        super().__init__(gateway, route, parent)
        self.world_id = route.params["world_id"]
        world = gateway.read_world_projection(self.world_id)
        self.title(f"{world.title} · 选择存档", "存档与世界分离；每个存档可含多个时间线或分支。")
        unavailable = False
        try:
            self.saves = (route.params["slots"] if "slots" in route.params
                          else gateway.list_saves(self.world_id))
        except Exception:
            self.saves = ()
            unavailable = True
            self.layout.addWidget(label("存档列表暂不可用；已有存档未被修改。请检查本地数据目录后重试。", "muted"))
        if not self.saves and not unavailable:
            self.layout.addWidget(label("当前没有由可信宿主提供的存档。", "muted"))
        self.list = QListWidget()
        for save in self.saves:
            item = QListWidgetItem(f"{save.name}\n最近游玩  {save.updated}   ·   {save.timeline_count} 条时间线/分支")
            item.setData(Qt.ItemDataRole.UserRole, save.id)
            self.list.addItem(item)
        self.layout.addWidget(self.list, 1)
        open_btn = button("载入选中存档", True)
        open_btn.setEnabled(bool(self.saves) and callable(getattr(gateway, "begin_restore", None)))
        open_btn.setToolTip("验证签名存档并恢复原时间线。" if open_btn.isEnabled() else "当前没有可恢复的存档。")
        open_btn.clicked.connect(self.open_selected)
        self.list.itemDoubleClicked.connect(lambda _: self.open_selected())
        self.layout.addWidget(open_btn)
        self.restore_button = open_btn
        self.restore_status_label = label("", "muted")
        self.layout.addWidget(self.restore_status_label)
        self.management_status = label("", "muted")
        self.layout.addWidget(self.management_status)
        if callable(getattr(gateway, "prepare_removal", None)):
            delete = button("删除选中存档")
            delete.clicked.connect(self.delete_selected)
            self.layout.addWidget(delete)

    def delete_selected(self):
        item = self.list.currentItem()
        if item is not None:
            self.request_removal("save", self.world_id, item.data(Qt.ItemDataRole.UserRole),
                                 completed=self.refresh_saves)

    def refresh_saves(self):
        try:
            saves = self.gateway.list_saves(self.world_id)
        except Exception:
            self.management_status.setText("无法核验最新存档列表；请稍后重试。")
            self.restore_button.setEnabled(False)
            return
        self.saves = saves
        self.list.clear()
        for save in saves:
            item = QListWidgetItem(f"{save.name}\n最近游玩  {save.updated}")
            item.setData(Qt.ItemDataRole.UserRole, save.id)
            self.list.addItem(item)
        self.restore_button.setEnabled(bool(saves))

    def open_selected(self):
        item = self.list.currentItem()
        if item is None or not callable(getattr(self.gateway, "begin_restore", None)):
            return
        self._selected_save_id = item.data(Qt.ItemDataRole.UserRole)
        try:
            self.gateway.begin_restore(self.world_id, self._selected_save_id)
        except Exception:
            self.restore_status_label.setText("无法开始恢复；当前世界没有改变。")
            return
        self.restore_button.setEnabled(False)
        self.restore_status_label.setText("正在验证存档与历史……")
        self._restore_timer = QTimer(self)
        self._restore_timer.timeout.connect(self._poll_restore)
        self._restore_timer.start(80)

    def _poll_restore(self):
        status = self.gateway.entry_status()
        if status.state == "starting":
            return
        self._restore_timer.stop()
        if status.state == "ready":
            self.go("stage", world_id=self.world_id, save_id=self._selected_save_id)
        else:
            self.restore_status_label.setText("存档验证或恢复失败；未进入该世界。")
            self.restore_button.setEnabled(True)


@dataclass(frozen=True)
class PageReceipt:
    read: _DeliveryRead
    item: _DeliveryItem
    state: str = "NOT_ENTERED"
    component: object | None = None
    received: bool = False
    content_ready: bool = False
    mounted: bool = False
    selected: bool = False
    failure: tuple | None = None
    presentation: str = "UNKNOWN"
    user_confirmation: str = "UNKNOWN"


@dataclass(frozen=True)
class _LateWrite:
    sequence: int
    read_identity: object
    item: _DeliveryItem
    component: object | None
    outcome: str
    failure: tuple | None


@dataclass(frozen=True)
class PageDeliveryEvidence:
    page: object
    window: object | None
    stack: object | None
    route: object
    events: tuple
    reads: tuple[_DeliveryRead, ...]
    items: tuple[PageReceipt, ...]
    recording_failures: tuple
    late_writes: tuple[_LateWrite, ...]


class _PageDelivery:
    """One construction attempt. Its history outlives its weak UI references."""

    def __init__(self, gateway, route, window=None, stack=None):
        self.identity = object()
        self.window = window
        self.stack = object() if stack is not None else None
        self.route = object()
        self._route = ref(route)
        self._stack = ref(stack) if stack is not None else None
        self._page = None
        self._binding = gateway._delivery_binding() if isinstance(gateway, DesktopProductGateway) else None
        self._events = []
        self._reads = []
        self._items = []
        self._components = {}
        self._recording_failures = []
        self._late_writes = []
        self._constructed = False
        self._mounted = False
        self._selected = False
        self._removed = False
        self._destroyed = False

    def attach(self, page):
        self._page = ref(page)
        page.destroyed.connect(self._on_destroyed)

    def snapshot(self):
        return PageDeliveryEvidence(
            self.identity, self.window, self.stack, self.route, tuple(self._events),
            tuple(self._reads), tuple(self._items), tuple(self._recording_failures),
            tuple(self._late_writes),
        )

    def event(self, name, error=None):
        failure = (error, error.__traceback__) if error is not None else None
        self._events.append((name, failure))

    def _publish(self, index, receipt):
        self._items[index] = receipt

    def update(self, index, **facts):
        if index is None:
            return
        prior = self._items[index]
        if prior.state in {"DELIVERED_TO_PAGE", "SKIPPED_STARTUP", "FAILED", "INTERRUPTED"}:
            return
        if prior.state in {"UNKNOWN", "CONFLICT", "STALE"}:
            facts["state"] = prior.state
        observed = replace(prior, **facts)
        try:
            self._publish(index, observed)
        except Exception as error:
            self._recording_failures.append((index, error, error.__traceback__))
            # The write was already observed even if publishing its receipt failed.
            self._items[index] = replace(observed, state="UNKNOWN")

    def receive(self, read):
        self._reads.append(read)
        start = len(self._items)
        for item in read.items:
            if read.page is not self.identity or item.coverage == "CONFLICT":
                state = "CONFLICT"
            elif read.outcome != "CONSUMED":
                state = "UNKNOWN"
            elif item.coverage != "BOUND":
                state = item.coverage
            elif read.binding != self._binding:
                state = "CONFLICT"
            else:
                state = "NOT_ENTERED"
            self._items.append(PageReceipt(read, item, state=state))
        return range(start, len(self._items))

    def component(self, index, widget, text):
        if index is None:
            return
        self._components[index] = (ref(widget), text)
        self.update(index, component=object(), state="COMPONENT_CREATED")

    def content_written(self, index, widget, text, error=None):
        if index is None:
            return
        if self._removed or self._destroyed:
            self._record_late_write(index, widget, error)
            return
        if error is not None:
            self.fail(index, error)
            return
        try:
            page = self._page()
            component, expected = self._components[index]
            label = widget.text_label if isinstance(widget, TypewriterOpening) else widget
            if (page is None or component() is not widget or page.action_effect_history.indexOf(widget) < 0
                    or expected != text or label.text() != expected):
                self.update(index, state="CONFLICT")
                return
            self.update(index, state="CONTENT_READY", content_ready=True)
            self.confirm(index)
        except Exception as error:
            self._recording_failures.append((index, error, error.__traceback__))
            self.update(index, state="UNKNOWN")

    def _record_late_write(self, index, widget, error):
        receipt = self._items[index]
        component = self._components.get(index)
        original = component[0]() if component is not None else None
        failure = (error, error.__traceback__) if error is not None else None
        if original is None:
            outcome = "UNKNOWN"
        elif original is not widget:
            outcome = "CONFLICT"
        else:
            outcome = "FAILED" if failure else "RETURNED"
        if any(event.item is receipt.item and event.component is receipt.component
               and event.outcome == outcome and event.failure == failure
               for event in self._late_writes):
            return
        self.event("LATE_WRITE", error)
        self._late_writes.append(_LateWrite(
            len(self._events) - 1, receipt.read.identity, receipt.item, receipt.component,
            outcome, failure,
        ))

    def fail(self, index, error):
        self.update(index, state="FAILED", failure=(error, error.__traceback__))

    def confirm(self, index):
        item = self._items[index]
        if (item.state != "CONTENT_READY" or not self._constructed or not self._mounted
                or not self._selected or self._removed or self._destroyed):
            return
        try:
            page = self._page()
            stack = self._stack()
            component, expected = self._components[index]
            widget = component()
            if (page is None or stack is None or widget is None
                    or page.action_effect_history.indexOf(widget) < 0):
                self.update(index, state="UNKNOWN")
                return
            if page.route is not self._route() or page._delivery is not self:
                self.update(index, state="CONFLICT")
                return
            label = widget.text_label if isinstance(widget, TypewriterOpening) else widget
            if label.text() != expected:
                self.update(index, state="CONFLICT")
                return
            if stack.indexOf(page) >= 0 and stack.currentWidget() is page:
                self.update(index, state="DELIVERED_TO_PAGE", mounted=True, selected=True)
        except Exception as error:
            self._recording_failures.append((index, error, error.__traceback__))
            self.update(index, state="UNKNOWN")

    def constructed(self):
        self._constructed = True
        self.event("CONSTRUCTED")

    def mounted(self, page, stack):
        self._mounted = self._page() is page and self._stack() is stack and stack.indexOf(page) >= 0
        self.event("MOUNTED" if self._mounted else "MOUNT_UNKNOWN")

    def selected(self, page, stack):
        self._selected = (self._mounted and self._page() is page and self._stack() is stack
                          and stack.indexOf(page) >= 0 and stack.currentWidget() is page)
        self.event("SELECTED" if self._selected else "SELECTION_UNKNOWN")
        if self._selected:
            for index in range(len(self._items)):
                self.confirm(index)

    def deselected(self):
        if self._selected:
            self._selected = False
            self.event("DESELECTED")

    def removed(self):
        self._removed = True
        self.deselected()
        self.event("REMOVED")

    def _on_destroyed(self, *_):
        self._destroyed = True
        self._components.clear()
        self.deselected()
        self.event("DESTROYED")
        for index, item in enumerate(self._items):
            if item.state in {"RECEIVED", "QUEUED", "COMPONENT_CREATED", "CONTENT_READY"}:
                self.update(index, state="INTERRUPTED")


class StagePage(Page):
    def __init__(self, gateway, route, parent=None, *, _delivery=None):
        super().__init__(gateway, route, parent)
        self._delivery = _delivery or _PageDelivery(gateway, route)
        self._delivery.attach(self)
        if callable(getattr(gateway, "leave_world", None)):
            self.back_button.clicked.disconnect()
            self.back_button.clicked.connect(self.leave_world)
            self.back_button.setToolTip("结束当前会话并返回世界选择。")
        self.world_id, self.save_id = route.params["world_id"], route.params.get("save_id")
        world = gateway.read_world_projection(self.world_id, self.save_id)
        self.world = world
        self.mode = QComboBox()
        self.mode.addItem("人物扮演", "roleplay")
        mode_row = QHBoxLayout()
        mode_row.addWidget(label(world.title, "sectionTitle"))
        mode_row.addStretch()
        mode_row.addWidget(label("运行模式", "muted"))
        mode_row.addWidget(self.mode)
        self.stage_buttons = []
        for text, dest in (("世界状态", "archive"), ("历史记录", "history"), ("时间线 / 回档", "timeline"), ("保存", "save")):
            action_button = button(text)
            if dest in {"history", "timeline"}:
                action_button.setEnabled(False)
                action_button.setToolTip("已授权的历史投影与恢复接口尚未接入。")
            elif dest == "save":
                action_button.setEnabled(callable(getattr(gateway, "begin_save", None)))
                action_button.setToolTip("在后台创建并签名当前世界的存档。" if action_button.isEnabled() else "真实存档接口尚未接入。")
            action_button.clicked.connect(lambda checked=False, d=dest: self.stage_action(d))
            mode_row.addWidget(action_button)
            self.stage_buttons.append(action_button)
        self.layout.addLayout(mode_row)

        history_heading = label("当前交互", "archiveHeading")
        history_heading.setObjectName("actionEffectHeading")
        interaction = QWidget()
        interaction.setObjectName("stageInteraction")
        self.interaction = interaction
        interaction_layout = QVBoxLayout(interaction)
        interaction_layout.setContentsMargins(0, 0, 0, 0)
        interaction_layout.setSpacing(6)
        self.layout.addWidget(history_heading)

        history_scroll = QScrollArea()
        history_scroll.setObjectName("actionEffectScroll")
        history_scroll.setWidgetResizable(True)
        history_scroll.setFrameShape(QFrame.Shape.NoFrame)
        history_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        history_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        history_scroll.setMinimumHeight(0)
        history_content = QWidget()
        history_content.setMinimumWidth(0)
        self.action_effect_history = QVBoxLayout(history_content)
        self.action_effect_history.setContentsMargins(0, 0, 0, 0)
        self.action_effect_history.setSpacing(2)
        self.action_effect_history.addStretch(1)
        history_scroll.setWidget(history_content)
        self.layout.addWidget(history_scroll, 1)
        self.history_scroll = history_scroll
        self._tail = HistoryTailFollower(history_scroll, self)
        self._sequence_initial = False
        self._collect_initial = False
        self._initial_queue = []
        self._initial_current = None
        self._revealing_initial = False

        self._history_placeholder = label("世界尚未呈现可展示的记录。", "muted")
        self._history_placeholder.setObjectName("actionEffectEmpty")
        self.action_effect_history.insertWidget(0, self._history_placeholder)
        self._unsubscribe_performance = gateway.subscribe_performance(self._on_performance)

        self.target_select = QComboBox()
        self.target_select.addItem("不指定目标", None)
        if not callable(getattr(gateway, "submit_input", None)):
            for target_ref in gateway.available_targets(self.world_id):
                self.target_select.addItem(target_ref, target_ref)
            interaction_layout.addWidget(self.target_select)
        self.response = label("就绪" if callable(getattr(gateway, "submit_input", None)) else "交互尚未接入可信异步宿主。", "muted")
        self.response.setObjectName("stageStatus")
        self.response.setMaximumHeight(30)
        self.layout.addWidget(self.response)
        self.input_area = QTextEdit()
        self.input_area.setPlaceholderText("描述想尝试的方法，并选择已观察目标……")
        self.input_area.setMinimumHeight(72)
        self.input_area.setMaximumHeight(120)
        self.input_area.installEventFilter(self)
        input_row = QHBoxLayout()
        input_row.addWidget(self.input_area, 1)
        self.submit = button("提交", True)
        self.submit.setEnabled(callable(getattr(gateway, "submit_input", None)))
        self.submit.setToolTip("后台执行玩家输入。" if self.submit.isEnabled() else "异步输入尚未接入。")
        self.input_area.setReadOnly(not self.submit.isEnabled())
        self.submit.clicked.connect(self.submit_action)
        input_row.addWidget(self.submit)
        interaction_layout.addLayout(input_row)
        self.retry_display_button = button("重试展示")
        self.retry_display_button.setVisible(False)
        self.retry_display_button.clicked.connect(self.retry_display)
        interaction_layout.addWidget(self.retry_display_button)
        if callable(getattr(gateway, "leave_world", None)):
            leave = button("结束当前会话")
            leave.setToolTip("结束当前会话；未保存的后续变化不会保留。")
            leave.clicked.connect(self.leave_world)
            leave.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            interaction_layout.addWidget(leave)
            self.leave_button = leave
        if callable(getattr(gateway, "prepare_removal", None)):
            delete_instance = button("删除当前运行实例")
            delete_instance.clicked.connect(lambda: self.request_removal(
                "instance", self.world_id, completed=lambda: self.go("__reset_worlds__")))
            interaction_layout.addWidget(delete_instance)
        self.management_status = label("", "muted")
        self.layout.addWidget(self.management_status)
        self.layout.addWidget(interaction, 0)
        self.mode.currentIndexChanged.connect(self.update_mode)
        self.update_mode()
        self._clarification_id = None
        self.opening = None
        opening_index = None
        if isinstance(gateway, DesktopProductGateway):
            text, read = gateway._take_opening(self._delivery.identity, self._delivery._binding)
            indices = self._delivery.receive(read)
            if text:
                opening_index = indices.start
                self._delivery.update(opening_index, state="RECEIVED", received=True)
        else:
            opening_reader = getattr(gateway, "take_opening", None)
            text = opening_reader() if callable(opening_reader) else ""
        if text:
            self._sequence_initial = True
            try:
                self.opening = self._animated_entry(
                    text, "authoredOpeningText", heading="序章", receipt=opening_index,
                )
            except BaseException as error:
                self._delivery.fail(opening_index, error)
                raise
            self._initial_current = self.opening
        self._collect_initial = True
        self._append_display()
        self._collect_initial = False
        if self.opening is not None:
            self.opening.start()
        self.model_label = label("", "muted")
        self.layout.insertWidget(self.layout.count() - 1, self.model_label)
        self.retry_model_button = button("重试本地模型预热")
        self.retry_model_button.hide()
        self.retry_model_button.clicked.connect(self.retry_model)
        interaction_layout.addWidget(self.retry_model_button)
        self._model_timer = QTimer(self)
        self._model_timer.timeout.connect(self._poll_model)
        if callable(getattr(gateway, "model_status", None)):
            self._poll_model()
            self._model_timer.start(100)

    def delivery_evidence(self):
        return self._delivery.snapshot()

    def _poll_model(self):
        status = self.gateway.model_status()
        self.model_label.setText({
            "warming": "本地模型正在后台预热；可以继续阅读序章。",
            "ready": "本地模型预热请求已完成。",
            "failed": "本地模型预热未完成；检查服务后可手动重试。",
            "not_configured": "尚未配置本地输入解释模型。",
        }.get(status.state, ""))
        self.retry_model_button.setVisible(status.state == "failed")

    def retry_model(self):
        try:
            self.gateway.retry_model_warmup()
        except Exception:
            self.response.setText("当前无法预热；输入仍保留在编辑框中。")
            return
        self._poll_model()

    def leave_world(self):
        try:
            self.gateway.leave_world()
        except Exception:
            self.response.setText("会话尚未结束；请稍后重试。")
            return
        self.go("__reset_worlds__")

    def _append_display(self):
        if isinstance(self.gateway, DesktopProductGateway):
            entries, read = self.gateway._consume_display(self._delivery.identity, self._delivery._binding)
            indices = self._delivery.receive(read)
        else:
            reader = getattr(self.gateway, "read_display", None)
            if not callable(reader):
                return ()
            entries = tuple(reader())
            indices = (None for _ in entries)
        shown = []
        for index, entry in zip(indices, entries):
            self._delivery.update(index, state="RECEIVED", received=True)
            # Startup consumption leaves the authorized facts available for a fresh OBSERVE.
            if self._collect_initial and entry.kind in {"fact", "observation"}:
                self._delivery.update(index, state="SKIPPED_STARTUP")
                continue
            if entry.kind not in {"fact", "dialogue", "clarification", "narrative", "observation", "action_feedback"}:
                self._delivery.update(index, state="UNKNOWN")
                continue
            if entry.kind == "clarification":
                self._clarification_id = entry.request_id
            try:
                self._append_history_line(entry.text, {
                    "fact": "actionEffectEntry", "dialogue": "dialogueEntry",
                    "clarification": "clarificationEntry", "narrative": "narrativeEntry",
                    "observation": "actionEffectEntry", "action_feedback": "actionEffectEntry",
                }[entry.kind], animate=self._collect_initial, receipt=index)
            except BaseException as error:
                self._delivery.fail(index, error)
                raise
            shown.append((entry.kind, getattr(entry, "request_id", None)))
        return tuple(shown)

    def _remove_placeholder(self):
        if self._history_placeholder:
            self._history_placeholder.hide()
            self._history_placeholder.deleteLater()
            self._history_placeholder = None

    def _animated_entry(self, text, name, *, heading="", receipt=None):
        self._remove_placeholder()
        item = TypewriterOpening(text, self, heading=heading, start=False)
        if receipt is not None:
            delivery = self._delivery
            delivery.component(receipt, item, text)
            item._delivery_write = lambda widget, error: delivery.content_written(receipt, widget, text, error)
        item.text_label.setObjectName(name)
        self.action_effect_history.insertWidget(self.action_effect_history.count() - 1, item)
        item.finished.connect(self._next_initial)
        item.finished.connect(self._tail.request)
        item.skip_requested.connect(self._reveal_initial)
        self._tail.request()
        return item

    def _play_initial(self, *, reveal):
        text, name, animate, receipt = self._initial_queue.pop(0)
        try:
            if not animate:
                self._static_history_line(text, name, receipt=receipt)
                return False
            item = self._animated_entry(text, name, receipt=receipt)
            if reveal:
                item.finish()
                return False
            self._initial_current = item
            item.start()
            return True
        except BaseException as error:
            self._delivery.fail(receipt, error)
            raise

    def _next_initial(self):
        if self._revealing_initial:
            return
        self._initial_current = None
        while self._initial_queue:
            if self._play_initial(reveal=False):
                return
        self._sequence_initial = False

    def _reveal_initial(self):
        if not self._sequence_initial:
            return
        self._revealing_initial = True
        try:
            if self._initial_current is not None:
                self._initial_current.finish()
            while self._initial_queue:
                self._play_initial(reveal=True)
            self._initial_current = None
            self._sequence_initial = False
        finally:
            self._revealing_initial = False
        self._tail.request()

    def _append_history_line(self, text: str, object_name: str, *, animate=False, receipt=None):
        if self._sequence_initial:
            self._initial_queue.append((text, object_name, animate, receipt))
            self._delivery.update(receipt, state="QUEUED")
        else:
            self._static_history_line(text, object_name, receipt=receipt)

    def _static_history_line(self, text, object_name, *, receipt=None):
        self._remove_placeholder()
        item = label(text)
        self._delivery.component(receipt, item, text)
        item.setObjectName(object_name)
        if object_name == "actionEffectEntry":
            configure_narrative_text(item)
        item.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.action_effect_history.insertWidget(self.action_effect_history.count() - 1, item)
        self._delivery.content_written(receipt, item, text)
        self._tail.request()

    def _on_performance(self, event):
        """Render only an allowlisted action/effect projection, never dialogue."""
        from .models import ActionEffectProjection

        if not isinstance(event, ActionEffectProjection):
            return
        parts = [part for part in (event.subject, event.action, event.effect) if part]
        if not parts:
            return
        self._append_history_line("  ·  ".join(parts), "actionEffectEntry")

    def update_mode(self):
        self.input_area.setPlaceholderText("描述想尝试的行动；不可确定的输入不会被强行执行。")

    def eventFilter(self, watched, event):
        if (watched is self.input_area and event.type() == QEvent.Type.KeyPress
                and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                and not event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
            self.submit_action()
            event.accept()
            return True
        return super().eventFilter(watched, event)

    def stage_action(self, dest):
        if dest == "archive":
            self.go("archive", world_id=self.world_id, save_id=self.save_id)
        elif dest == "history":
            self.go("history", world_id=self.world_id, save_id=self.save_id)
        elif dest == "timeline":
            self.go("timeline", world_id=self.world_id, save_id=self.save_id)
        elif dest == "save":
            try:
                self.gateway.begin_save()
            except Exception:
                self.response.setText("当前无法开始保存；世界状态没有改变。")
                return
            self.response.setText("正在后台验证并创建存档……")
            self._save_timer = QTimer(self)
            self._save_timer.timeout.connect(self._poll_save)
            self._save_timer.start(80)

    def _poll_save(self):
        status = self.gateway.save_status()
        if status.state == "saving":
            return
        self._save_timer.stop()
        if status.state == "saved":
            self.response.setText("存档已验证并保存；结束会话后可以从世界页面恢复。")
        else:
            self.response.setText("存档未完成；请稍后重试，当前世界仍在运行。")

    def submit_action(self):
        if not self.submit.isEnabled() and getattr(self, "_pending_request", None) is not None:
            self.response.setText("上一请求仍在处理；请等待结果。")
            return
        if not callable(getattr(self.gateway, "submit_input", None)):
            self.response.setText("玩家输入尚未接入可信异步宿主；未提交行动。")
            return
        raw = self.input_area.toPlainText().strip()
        if not raw:
            self.response.setText("请输入行动或问题后再提交。")
            return
        self.response.setText("正在受理请求……")
        try:
            if self._clarification_id is None:
                request_id = self.gateway.submit_input(raw)
            else:
                request_id = self.gateway.submit_input(raw, clarification_id=self._clarification_id)
        except ModelNotReady as exc:
            self.response.setText("本地模型正在预热；输入已保留，请就绪后再次提交。"
                                  if exc.state == "warming" else
                                  "本地模型预热未完成；输入已保留，请检查服务并重试预热。")
            self._poll_model()
            return
        except Exception:
            self.response.setText("输入未受理；请检查会话状态。")
            return
        self._reveal_initial()
        self._pending_request = request_id
        self._handled_terminal = None
        self._append_history_line(f"你：{raw}", "playerInputEntry")
        self.input_area.clear()
        self.submit.setEnabled(False)
        self.retry_display_button.setVisible(False)
        self.response.setText("已受理，正在理解输入……")
        if not hasattr(self, "_task_timer"):
            self._task_timer = QTimer(self)
            self._task_timer.timeout.connect(self._poll_task)
        self._task_timer.start(80)

    def _poll_task(self):
        request_id = getattr(self, "_pending_request", None)
        if request_id is None or getattr(self, "_handled_terminal", None) == request_id:
            return
        try:
            status = self.gateway.input_status(request_id)
        except Exception:
            self._task_timer.stop()
            self.response.setText("会话已变化；旧请求不再展示。")
            self._handled_terminal = request_id
            self.submit.setEnabled(True)
            return
        if status.request_id != request_id:
            return
        if status.execution.value in {"accepted", "running"}:
            self.response.setText("已受理，正在理解输入……" if status.execution.value == "accepted" else "正在处理输入……")
            return
        if getattr(self, "_retrying_display", False) and status.delivery.value == "pending":
            self.response.setText("正在重新检查并展示已提交结果……")
            return
        self._task_timer.stop()
        self._retrying_display = False
        self._handled_terminal = request_id
        shown = self._append_display()
        has_clarification = ("clarification", request_id) in shown
        has_narrative = ("narrative", request_id) in shown
        if status.outcome_status != "clarification_required" or not has_clarification:
            self._clarification_id = None
        if status.delivery.value == "stale":
            self.response.setText("展示已失效；当前世界事实不因此回滚。")
        elif status.delivery.value == "retryable":
            self.response.setText("行动已提交，展示暂未送达；可以只重试展示。")
            self.retry_display_button.setVisible(True)
        elif status.outcome_status == "reasoning_unavailable":
            reason = {
                "input_provider_unavailable": "输入理解服务未配置；请求未完成。",
                "input_provider_configuration_invalid": "输入理解服务配置无效；请求未完成。",
                "input_provider_timeout": "输入理解服务超时；请求未完成。",
                "input_provider_invalid_response": "输入理解服务响应无效；请求未完成。",
                "input_provider_unreachable": "输入理解服务暂不可达；请求未完成。",
            }.get(status.recovery_code, "输入理解服务暂不可用；请求未完成。")
            self.response.setText(reason)
            self._append_history_line("这次输入未能处理；请稍后重试或检查本地服务。", "statusEntry")
        elif status.outcome_status == "unparseable":
            self.response.setText("没有理解这次输入；请求已结束。")
            if not has_narrative:
                self._append_history_line("没有理解这次输入；请换一种说法。", "statusEntry")
        elif status.outcome_status == "clarification_required":
            self.response.setText("请求已结束：等待补充信息。")
            if not has_clarification:
                self._append_history_line("这次澄清暂不可用；请重新明确描述你的意图。", "statusEntry")
        elif status.outcome_status == "observed":
            self.response.setText("查看已完成。")
        elif status.outcome_status == "target_unavailable":
            self.response.setText("目标当前不可见；请重新描述要查看的对象。")
        elif status.outcome_status == "observation_empty":
            self.response.setText("当前没有可展示的观察结果。")
        elif status.outcome_status == "clarification_expired":
            self.response.setText("之前的问题已失效；请重新提出完整请求。")
        elif status.outcome_status == "clarification_cancelled":
            self.response.setText("已取消之前的请求；世界状态未因此改变。")
        elif status.execution.value in {"cancelled", "expired", "stale"}:
            self.response.setText("请求已取消或世界已变化；没有执行旧请求。")
            self._append_history_line("本次请求没有继续处理。", "statusEntry")
        elif status.execution.value == "failed":
            self.response.setText("请求未完成：处理失败。")
            self._append_history_line("处理暂时失败；请稍后重试。", "statusEntry")
        elif status.outcome_status == "unresolved":
            self.response.setText("请求已结束：行动未能裁定。")
            if not has_narrative:
                self._append_history_line("这次尝试尚无足够依据形成已确认结果。", "statusEntry")
        elif status.outcome_status == "rejected":
            self.response.setText("请求已结束：行动未获准处理。")
            self._append_history_line("这次请求没有进入行动裁定。", "statusEntry")
        elif status.outcome_status == "failed":
            self.response.setText("行动已裁定：未达成预期结果。")
            if not any(kind in {"fact", "dialogue", "action_feedback"} for kind, _ in shown):
                self._append_history_line("这次行动没有达成预期结果。", "statusEntry")
        elif status.outcome_status == "resolved":
            self.response.setText("行动已完成。")
            if not any(kind in {"fact", "dialogue"} for kind, _ in shown):
                self._append_history_line("这次行动已确认，但没有可展示的结果。", "statusEntry")
        elif status.outcome_status == "goal_already_satisfied":
            self.response.setText("请求已结束；结果见历史。")
        elif status.outcome_status == "executed_no_observable_change":
            self.response.setText("请求已结束；结果见历史。")
        else:
            self.response.setText("请求已结束：没有已确认的行动结果。" if status.execution.value == "completed" else "请求未完成。")
            self._append_history_line("这次请求没有产生可展示的行动结果。", "statusEntry")
        try:
            emit_input_diagnostic(request_id, "ui_terminal",
                                  outcome_status=status.outcome_status,
                                  delivery=status.delivery.value,
                                  ui_status=self.response.text(),
                                  display_kinds=sorted({kind for kind, _ in shown}))
        except Exception:
            pass
        self.submit.setEnabled(True)

    def retry_display(self):
        try:
            self.gateway.retry_display(self._pending_request)
        except Exception:
            self.response.setText("当前无法重新展示；世界事实不会因此重做。")
            return
        self.retry_display_button.setVisible(False)
        self.response.setText("正在重新检查并展示已提交结果……")
        self._handled_terminal = None
        self._retrying_display = True
        self._task_timer.start(80)


class ArchivePage(Page):
    def __init__(self, gateway, route, parent=None):
        super().__init__(gateway, route, parent)
        self.title("世界状态")
        self.panel = ArchivePanel(gateway, route.params["world_id"])
        self.panel.setMinimumWidth(0)
        self.panel.setMaximumWidth(16777215)
        self.panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.layout.addWidget(self.panel, 1)


class HistoryPage(Page):
    def __init__(self, gateway, route, parent=None):
        super().__init__(gateway, route, parent)
        self.title("历史记录", "授权历史投影尚未接入。")
        world = gateway.read_world_projection(route.params["world_id"], route.params.get("save_id"))
        for event in world.known_events:
            self.layout.addWidget(label(f"◇  {event}"))
        if not world.known_events:
            self.layout.addWidget(label("暂无可展示的已授权历史记录。", "muted"))
        self.layout.addStretch()


class TimelinePage(Page):
    def __init__(self, gateway, route, parent=None):
        super().__init__(gateway, route, parent)
        self.world_id, self.save_id = route.params["world_id"], route.params.get("save_id")
        self.title("时间线与回档", "正式分支预览与恢复尚未接入。")
        self.warning = label("此页面不会执行回档，也不会修改世界状态。", "muted")
        self.layout.addWidget(self.warning)
        self.timelines = gateway.list_timelines(self.save_id) if self.save_id else ()
        self.timeline_select = QComboBox()
        for timeline in self.timelines:
            self.timeline_select.addItem(timeline.name, timeline.id)
        self.layout.addWidget(label("原时间线", "archiveHeading"))
        self.layout.addWidget(self.timeline_select)
        self.events = QListWidget()
        self.layout.addWidget(label("回档节点", "archiveHeading"))
        self.layout.addWidget(self.events, 1)
        self.preview = label("选择一个节点以预览分支。", "muted")
        self.layout.addWidget(label("新分支预览", "archiveHeading"))
        self.layout.addWidget(self.preview)
        self.timeline_select.currentIndexChanged.connect(self.populate_events)
        self.events.currentRowChanged.connect(self.update_preview)
        self.populate_events()
        actions = QHBoxLayout()
        cancel = button("取消 / 返回舞台")
        cancel.clicked.connect(lambda: self.navigate.emit("__back__", {}))
        confirm = button("恢复当前节点", True)
        confirm.setEnabled(False)
        confirm.setToolTip("真实恢复接口尚未接入。")
        confirm.clicked.connect(self.confirm_preview)
        actions.addWidget(cancel)
        actions.addWidget(confirm)
        self.layout.addLayout(actions)

    def selected_timeline(self):
        index = self.timeline_select.currentIndex()
        return self.timelines[index] if 0 <= index < len(self.timelines) else None

    def populate_events(self):
        self.events.clear()
        timeline = self.selected_timeline()
        if timeline:
            for event in timeline.events:
                item = QListWidgetItem(f"{event.time}  ·  {event.title}\n{event.description}")
                item.setData(Qt.ItemDataRole.UserRole, event.id)
                self.events.addItem(item)
        if self.events.count():
            self.events.setCurrentRow(0)
        self.update_preview()

    def update_preview(self, *_):
        timeline, item = self.selected_timeline(), self.events.currentItem()
        if timeline and item:
            self.preview.setText(f"从「{item.text().splitlines()[0]}」创建待授权分支预览；来源：{timeline.name}。原时间线保持不变。")

    def confirm_preview(self):
        self.warning.setText("真实恢复尚未接入；没有执行回档。")


class SettingsPage(Page):
    def __init__(self, gateway, route, parent=None):
        super().__init__(gateway, route, parent)
        self.title("设置", "Anchor Desktop M0.5")
        host_state = ("可启动经验证的新世界会话" if callable(getattr(gateway, "begin_world", None))
                      else "尚未配置")
        self.layout.addWidget(label("界面：深色低饱和\n组合头像：可替换的稳定渲染适配器\n世界包与运行宿主：" + host_state))
        self.layout.addStretch()


class ManagementPage(Page):
    def __init__(self, gateway, route, parent=None):
        super().__init__(gateway, route, parent)
        self.title("管理世界与存档", "世界包、运行实例与保存槽分别管理；确认前不会删除资源。")
        self.worlds = QComboBox()
        reader = getattr(gateway, "management_worlds", None)
        if not callable(reader):
            self.layout.addWidget(label("管理接口尚未接入。"))
            return
        for world in reader():
            self.worlds.addItem(world.title, world.world_id)
        self.layout.addWidget(self.worlds)
        self.management_status = label("", "muted")
        self.layout.addWidget(self.management_status)
        self.layout.addWidget(label("内置包移除只隐藏目录入口，源码和存档保留。永久删除持久世界实例尚无安全的所有权目录支持。"))
        remove = button("移除所选世界包")
        remove.clicked.connect(lambda: self.request_removal("package", self.worlds.currentData(), completed=self.refresh_management))
        self.layout.addWidget(remove)
        restore = button("恢复所选包的目录显示")
        restore.clicked.connect(self.restore_visibility)
        self.layout.addWidget(restore)
        saves = button("查看／恢复／删除所选世界的存档")
        saves.clicked.connect(lambda: self.go("saves", world_id=self.worlds.currentData()))
        self.layout.addWidget(saves)
        instance = button("删除所选世界的当前运行实例")
        instance.clicked.connect(lambda: self.request_removal("instance", self.worlds.currentData(), completed=lambda: self.go("__reset_worlds__")))
        self.layout.addWidget(instance)
        self.layout.addStretch()
        self.worlds.currentIndexChanged.connect(self.refresh_management)
        self.refresh_management()

    def refresh_management(self):
        world_id = self.worlds.currentData()
        if world_id is not None:
            hidden = self.gateway.package_hidden(world_id)
            self.management_status.setText("此包已隐藏；存档访问仍保留。" if hidden else "所选资源可供管理；存档内容仍须独立核验。")

    def restore_visibility(self):
        try:
            self.gateway.restore_package_visibility(self.worlds.currentData())
            self.refresh_management()
        except Exception:
            self.management_status.setText("未能恢复目录显示；请稍后重试。")


PAGE_TYPES = {
    "home": HomePage, "worlds": WorldListPage, "world_detail": WorldDetailPage,
    "saves": SaveListPage, "stage": StagePage, "archive": ArchivePage,
    "history": HistoryPage, "timeline": TimelinePage, "settings": SettingsPage,
    "management": ManagementPage,
}
