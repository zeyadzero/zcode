"""3.33.0 Logs tool: journal page (stubbed journalctl), stats aggregation,
incident postmortem flow, panel wiring and delegation. Offscreen-safe."""
import os
import re
import sys
import tempfile

os.environ["HOME"] = tempfile.mkdtemp()          # isolate QSettings (lang)
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PyQt5.QtWidgets import QApplication

app = QApplication(sys.argv)
from zcode.i18n import install_guards
install_guards()
from zcode import logtabs
from zcode.logtabs import (LogsTabsPanel, JournalPage, StatsPage, IncidentsPage,
                           level_of, aggregate_levels, top_sources, bucket_hours,
                           render_postmortem)

fails = []

def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)

AR = re.compile(r"[؀-ۿ]")

# 1. parsing units
check("level_of", level_of("kernel: panic emerg now") == "emerg"
      and level_of("2024 app ERROR boom") == "err"
      and level_of("warn: disk slow") == "warning"
      and level_of("all good") == "info")
agg = aggregate_levels(["err x", "error y", "warn z", "ok", "ok2"])
check("aggregate_levels", agg.get("err") == 2 and agg.get("warning") == 1 and agg.get("info") == 2)
tops = top_sources(["Jan 1 00:00:01 sshd[12]: x", "Jan 1 00:00:02 sshd[13]: y",
                    "Jan 1 00:00:03 cron: z"])
check("top_sources", tops[0][0] == "sshd" and tops[0][1] == 2)
b = bucket_hours(["Jan 1 00:12:00 a", "Jan 1 00:40:00 b", "Jan 1 01:01:00 c"])
check("bucket_hours", b.get("Jan 1 00") == 2 and b.get("Jan 1 01") == 1)
pm = render_postmortem("outage", "2026-01-01T00:00:00", [("2026-01-01T00:01:00", "paged")])
check("render_postmortem", pm.startswith("# Postmortem: outage") and "paged" in pm)

# 2. JournalPage without journalctl: honest note, load() is a no-op
nojc = lambda c: None
j = JournalPage(which=nojc)
check("journal note when missing", AR.search(j.note.text()) is None)  # EN mode
j.load()  # must not explode
check("journal load no-op without journalctl", not hasattr(j, "_lines"))

# 3. JournalPage with fake journalctl via CmdRunner stub
class FakeJournal(JournalPage):
    def run(self, args, input_text=None, on_done=None):
        self.last_args = args
        on_done("line one\nerror line two\nline three", 0)
fj = FakeJournal(which=lambda c: "/bin/journalctl")
fj.unit.setText("sshd.service")
fj.load()
check("journal args carry unit", "-u" in fj.last_args and "sshd.service" in fj.last_args)
check("journal renders lines", "line one" in fj.view.toPlainText())
fj.filter_edit.setText("error")
check("journal filter", fj.view.toPlainText().strip() == "error line two"
      and fj.count.text() == "1/3")

# 4. StatsPage on a real file
d = tempfile.mkdtemp()
lf = os.path.join(d, "app.log")
with open(lf, "w") as f:
    f.write("Jan 1 00:00:01 web[1]: started\nJan 1 00:01:02 web[1]: error boom\nwarn me\n")
sp = StatsPage()
sp.path.setText(lf)
sp.analyze()
lvls = {sp.table.item(i, 0).text(): sp.table.item(i, 1).text() for i in range(sp.table.rowCount())}
check("stats levels", lvls.get("err") == "1" and lvls.get("warning") == "1")
srcs = {sp.sources.item(i, 0).text() for i in range(sp.sources.rowCount())}
check("stats sources", "web" in srcs)
check("stats summary EN-only", AR.search(sp.summary.text()) is None)
sp.path.setText(os.path.join(d, "missing.log"))
sp.analyze()
check("stats missing file honest", "cannot read" in sp.summary.text())

# 5. IncidentsPage flow
ip = IncidentsPage()
ip._gen()
check("incident gen needs notes", "first" in ip.out.toPlainText())
ip.title.setText("db down")
ip._start()
check("incident start stamps", "incident started" in ip.out.toPlainText())
ip.note_edit.setText("got paged")
ip._add()
ip.note_edit.setText("restarted db")
ip._add()
check("incident notes in table", ip.table.rowCount() == 2)
ip._gen()
out = ip.out.toPlainText()
check("postmortem generated", out.startswith("# Postmortem: db down")
      and "got paged" in out and "restarted db" in out)

# 6. panel wiring: 4 sub-tabs, delegation to the Files page, EN-only tab labels
p = LogsTabsPanel()
check("4 sub-tabs", p.tabs.count() == 4)
check("delegation to LogPanel", hasattr(p, "load_file") or p.files is not None)

# 7. mainwindow wires LogsTabsPanel as the Logs tool; after the startup
# language sweep the sub-tab labels are single-language (raw pairs at
# construction are what the sweep translates, like every other panel)
from zcode.mainwindow import MainWindow
w = MainWindow(tempfile.mkdtemp())
check("mainwindow Logs tool is LogsTabsPanel", isinstance(w.log_panel, LogsTabsPanel))
from zcode.i18n import apply_language
apply_language(w, "en", app)
labels = [w.log_panel.tabs.tabText(i) for i in range(w.log_panel.tabs.count())]
check("tab labels EN-only after sweep", not any(AR.search(t) for t in labels))
apply_language(w, "ar", app)
labels = [w.log_panel.tabs.tabText(i) for i in range(w.log_panel.tabs.count())]
check("tab labels AR-only after toggle", all(AR.search(t) for t in labels))

print("FAILS: " + (", ".join(fails) if fails else "none"))
print("TOTAL " + ("FAIL" if fails else "PASS"))
sys.exit(1 if fails else 0)
