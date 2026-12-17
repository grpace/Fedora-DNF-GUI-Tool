"""Load the Kirigami UI for an :class:`AppController`."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QUrl
from PyQt6.QtQml import QQmlApplicationEngine

QML_DIR = Path(__file__).resolve().parent / "qml"
MAIN_QML = QML_DIR / "Main.qml"
# The app icon (also installed as the dnf-gui theme icon by the RPM and install.sh).
APP_ICON = Path(__file__).resolve().parent / "app_icon.svg"

# What a missing QML import means on Fedora.
REQUIRED_PACKAGES = ("kf6-kirigami", "kf6-kirigami-addons", "kf6-qqc2-desktop-style",
                     "qt6-qtdeclarative")

# Qt messages that come from KDE's libraries, not from this app, and that
# the warning-free checks (the ``ui`` test fixture, ``screenshots.py
# --strict``) therefore skip. Match the whole text; never add a pattern.
#
# KI18n's QML library keeps its language-change watcher as a static QObject
# (``s_watcher`` in src/i18n-qml/klocalizedqmlcontext.cpp), so it belongs to
# whichever thread loads the library. Under PyQt that is Qt's QML loader
# thread, and installing it as an event filter on the QApplication (main
# thread) is refused with this warning. Kirigami Addons 1.16 started using
# KI18n's QML types (its private I18n.qml), so the Settings page's FormCard
# triggers it; a QML file that only imports org.kde.ki18n does too, with
# none of this app's code. The only loss is live retranslation when the
# system language changes, which this English-only app doesn't have.
# Seen with KI18n 6.33.0 and Qt 6.12.1; still in KI18n master on 2026-12-17:
# https://invent.kde.org/frameworks/ki18n/-/blob/v6.33.0/src/i18n-qml/klocalizedqmlcontext.cpp#L94-102
# No upstream report found (searched bugs.kde.org for the message,
# "installEventFilter", "LanguageChangeWatcher" and "s_watcher", and
# KI18n's merge requests). The same warning was fixed for KI18n's core
# library, but not for this watcher, in
# https://invent.kde.org/frameworks/ki18n/-/merge_requests/187
KNOWN_UPSTREAM_MESSAGES = frozenset({
    "QObject::installEventFilter(): Cannot filter events for objects in a different thread.",
})


class UiLoadError(RuntimeError):
    """The QML couldn't load (usually a missing Kirigami package)."""


def load(controller, warnings: list | None = None) -> tuple[QQmlApplicationEngine, object]:
    """Create the engine and window. Raises :class:`UiLoadError`."""
    from PyQt6 import sip
    from PyQt6.QtQuick import QQuickWindow

    engine = QQmlApplicationEngine()
    collected = warnings if warnings is not None else []
    engine.warnings.connect(lambda ws: collected.extend(w.toString() for w in ws))
    from dnf_gui.ui.i18n import LocalizedContext
    i18n = LocalizedContext(engine)  # parented: lives as long as the engine
    engine.rootContext().setContextObject(i18n)
    engine.rootContext().setContextProperty("App", controller)
    engine.load(QUrl.fromLocalFile(str(MAIN_QML)))
    roots = engine.rootObjects()
    if not roots:
        detail = "\n".join(collected[-5:])
        raise UiLoadError(detail or "Main.qml produced no window")
    window = sip.cast(roots[0], QQuickWindow)
    controller.set_window(window)
    return engine, window


def unload(engine, controller) -> None:
    """Tear down the UI before the controller, so no binding sees a dead App."""
    controller.set_window(None)
    for root in engine.rootObjects():
        root.deleteLater()
    engine.deleteLater()
    from PyQt6.QtCore import QCoreApplication, QEvent
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
