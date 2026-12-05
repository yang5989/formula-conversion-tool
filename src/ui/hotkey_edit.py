"""
热键录入控件 —— 点一下，直接按组合键，自动捕获。

为什么不用普通 QLineEdit 让用户手打：
  1. 手打容易错（"ctrl+alt+g" 打成 "ctr+alt+g"），而且错了没提示
  2. 用户不知道支持哪些键
  3. 无法直观确认「我按的确实是这个组合」

用法：
    box = HotkeyEdit("ctrl+alt+q")
    box.hotkey()          # -> "ctrl+alt+q"
    box.set_hotkey("...")

交互：
    · 点击 → 进入捕获状态（边框变色，提示"请按键"）
    · 按下组合键 → 实时显示，松开修饰键后确认
    · Esc → 取消捕获，恢复原值
    · Backspace/Delete → 清空
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QLineEdit

# Qt 键值 → 我们的热键名
_SPECIAL = {
    Qt.Key_Space: 'space',
    Qt.Key_Insert: 'insert',
    Qt.Key_Delete: 'delete',
    Qt.Key_Home: 'home',
    Qt.Key_End: 'end',
    Qt.Key_PageUp: 'page_up',
    Qt.Key_PageDown: 'page_down',
    Qt.Key_Print: 'print_screen',
    Qt.Key_Return: 'enter',
    Qt.Key_Enter: 'enter',
    Qt.Key_Tab: 'tab',
    Qt.Key_Backspace: 'backspace',
    Qt.Key_Up: 'up',
    Qt.Key_Down: 'down',
    Qt.Key_Left: 'left',
    Qt.Key_Right: 'right',
}

# 修饰键（单独按下不构成有效热键）
_MODIFIER_KEYS = {
    Qt.Key_Control, Qt.Key_Alt, Qt.Key_Shift,
    Qt.Key_Meta, Qt.Key_AltGr, Qt.Key_CapsLock,
}


def _key_name(key: int) -> str | None:
    """Qt.Key → 热键名，无法识别返回 None"""
    # 字母 A-Z
    if Qt.Key_A <= key <= Qt.Key_Z:
        return chr(ord('a') + (key - Qt.Key_A))
    # 数字 0-9（主键盘）
    if Qt.Key_0 <= key <= Qt.Key_9:
        return chr(ord('0') + (key - Qt.Key_0))
    # F1-F12
    if Qt.Key_F1 <= key <= Qt.Key_F12:
        return f'f{key - Qt.Key_F1 + 1}'
    # 特殊键
    if key in _SPECIAL:
        return _SPECIAL[key]
    return None


class HotkeyEdit(QLineEdit):
    """点击后按组合键即可录入的热键输入框。"""

    hotkey_changed = Signal(str)

    def __init__(self, hotkey: str = '', parent=None):
        super().__init__(parent)
        self._capturing = False
        self._mods = set()
        self._main_key = ''
        self._original = hotkey
        self.setReadOnly(True)
        self.setPlaceholderText('点击后按下组合键')
        self.set_hotkey(hotkey)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip('点击后直接按组合键即可录入，Esc 取消，Backspace 清空')

    # ---------- 对外接口 ----------

    def hotkey(self) -> str:
        """当前热键字符串，如 'ctrl+alt+q'；空字符串表示未设置"""
        return self.text().strip().lower()

    def set_hotkey(self, combo: str):
        self.setText((combo or '').strip().lower())
        self._original = self.text()

    # ---------- 捕获逻辑 ----------

    def focusInEvent(self, e):
        super().focusInEvent(e)
        self._begin_capture()

    def mousePressEvent(self, e):
        super().mousePressEvent(e)
        if not self._capturing:
            self._begin_capture()

    def focusOutEvent(self, e):
        if self._capturing:
            self._end_capture(restore=True)
        super().focusOutEvent(e)

    def _begin_capture(self):
        self._capturing = True
        self._mods.clear()
        self._main_key = ''
        self._original = self.text()
        self.setText('')
        self.setPlaceholderText('请按组合键…')
        self.setStyleSheet(
            'background:#1f2937; color:#58a6ff; border:1px solid #58a6ff;'
            'border-radius:4px; padding:5px 9px; font-size:12px;')

    def _end_capture(self, restore: bool = False, accepted: bool = False):
        self._capturing = False
        self.setStyleSheet('')
        self.setPlaceholderText('点击后按下组合键')
        if restore:
            self.setText(self._original)
        elif accepted:
            self.hotkey_changed.emit(self.hotkey())

    def keyPressEvent(self, e: QKeyEvent):
        if not self._capturing:
            # 未处于捕获状态时，禁止普通编辑
            return

        key = e.key()

        # Esc 取消
        if key == Qt.Key_Escape:
            self._end_capture(restore=True)
            self.clearFocus()
            return

        # Backspace / Delete 清空
        if key in (Qt.Key_Backspace, Qt.Key_Delete) and not self._mods:
            self.setText('')
            self._original = ''
            self._end_capture(restore=False)
            self.hotkey_changed.emit('')
            self.clearFocus()
            return

        # 修饰键：记录，不确认
        if key in _MODIFIER_KEYS:
            if key == Qt.Key_Control:
                self._mods.add('ctrl')
            elif key == Qt.Key_Alt:
                self._mods.add('alt')
            elif key == Qt.Key_Shift:
                self._mods.add('shift')
            elif key in (Qt.Key_Meta,):
                self._mods.add('win')
            self.setText('+'.join(sorted(self._mods)) + '+…')
            return

        # 主键
        name = _key_name(key)
        if name is None:
            return  # 不认识的键，忽略

        # Win32 RegisterHotKey 要求至少一个修饰键，
        # 裸按字母会失败（注册返回 0 但看不出原因），所以这里直接拒绝
        if not self._mods:
            self.setText('')
            self.setPlaceholderText('需要修饰键：Ctrl / Alt / Shift / Win')
            return

        # 组装
        parts = []
        for m in ('ctrl', 'alt', 'shift', 'win'):
            if m in self._mods:
                parts.append(m)
        parts.append(name)
        combo = '+'.join(parts)

        self.setText(combo)
        self._original = combo
        self._end_capture(restore=False)
        self.hotkey_changed.emit(combo)
        self.clearFocus()

    def keyReleaseEvent(self, e: QKeyEvent):
        # 松开最后一个修饰键时，如果只有修饰键没有主键，回到提示态
        if self._capturing:
            key = e.key()
            if key == Qt.Key_Control:
                self._mods.discard('ctrl')
            elif key == Qt.Key_Alt:
                self._mods.discard('alt')
            elif key == Qt.Key_Shift:
                self._mods.discard('shift')
            elif key == Qt.Key_Meta:
                self._mods.discard('win')
            if not self._mods and not self._main_key:
                self.setText('')
                self.setPlaceholderText('请按组合键…')
        super().keyReleaseEvent(e)
