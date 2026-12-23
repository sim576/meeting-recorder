"""메인 스레드에서 띄우는 네이티브 대화상자 (NSAlert)."""

from __future__ import annotations

from AppKit import (
    NSAlert,
    NSAlertFirstButtonReturn,
    NSAlertSecondButtonReturn,
    NSApplication,
    NSMakeRect,
    NSOpenPanel,
    NSPopUpButton,
    NSTextField,
)

from .i18n import tr


def _activate() -> None:
    NSApplication.sharedApplication().activateIgnoringOtherApps_(True)


def ask_meeting_name(default: str) -> str | None:
    """미팅명 입력. '녹음 취소'를 누르면 None."""
    default = tr(default)
    alert = NSAlert.alloc().init()
    alert.setMessageText_(tr("미팅명을 입력하세요"))
    alert.setInformativeText_(tr("지금 진행 중인 캘린더 일정이 없습니다. 녹음은 이미 시작됐어요."))
    alert.addButtonWithTitle_(tr("확인"))
    alert.addButtonWithTitle_(tr("녹음 취소"))
    field = NSTextField.alloc().initWithFrame_(NSMakeRect(0, 0, 320, 24))
    field.setStringValue_(default)
    alert.setAccessoryView_(field)
    alert.window().setInitialFirstResponder_(field)
    _activate()
    resp = alert.runModal()
    if resp == NSAlertFirstButtonReturn:
        return (field.stringValue() or "").strip() or default
    return None


def choose_event(options: list[str]) -> int | None:
    """일정이 여러 개일 때 선택. 선택한 인덱스, '직접 입력'이면 None."""
    alert = NSAlert.alloc().init()
    alert.setMessageText_(tr("어떤 미팅을 녹음하나요?"))
    alert.setInformativeText_(tr("지금 진행 중인 일정이 여러 개입니다."))
    alert.addButtonWithTitle_(tr("선택"))
    alert.addButtonWithTitle_(tr("직접 입력"))
    popup = NSPopUpButton.alloc().initWithFrame_pullsDown_(NSMakeRect(0, 0, 400, 26), False)
    for i, opt in enumerate(options, start=1):
        popup.addItemWithTitle_(f"{i}. {tr(opt)}")
    alert.setAccessoryView_(popup)
    _activate()
    resp = alert.runModal()
    if resp == NSAlertFirstButtonReturn:
        return int(popup.indexOfSelectedItem())
    return None


def confirm(title: str, message: str, ok: str = "확인", cancel: str = "취소") -> bool:
    alert = NSAlert.alloc().init()
    alert.setMessageText_(tr(title))
    alert.setInformativeText_(tr(message))
    alert.addButtonWithTitle_(tr(ok))
    if cancel:
        alert.addButtonWithTitle_(tr(cancel))
    _activate()
    return alert.runModal() == NSAlertFirstButtonReturn


def info(title: str, message: str) -> None:
    confirm(title, message, ok="확인", cancel="")


def pick_json_file() -> str | None:
    panel = NSOpenPanel.openPanel()
    panel.setTitle_(tr("Google Cloud에서 받은 OAuth 클라이언트 JSON 파일을 선택하세요"))
    panel.setAllowedFileTypes_(["json"])
    panel.setCanChooseDirectories_(False)
    panel.setAllowsMultipleSelection_(False)
    _activate()
    if panel.runModal() == 1:  # NSModalResponseOK
        return str(panel.URLs()[0].path())
    return None


__all__ = ["ask_meeting_name", "choose_event", "confirm", "info", "pick_json_file", "NSAlertSecondButtonReturn"]
