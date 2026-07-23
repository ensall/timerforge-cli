import tempfile
import unittest
from pathlib import Path

from timerforge.render import render_service, render_timer, write_units
from timerforge.spec import SpecError, build_spec, load_spec, parse_environment

SPEC_TEXT = """[job]
name = dns-records
description = Refresh DNS record snapshots
command = /usr/bin/python3 -m dnsrec.sync --zone /etc/dnsrec/zone.json
schedule = *-*-* 00/15:00:00
user = dnsrec
working_directory = /var/lib/dnsrec
environment = DNSREC_MODE=apply, DNSREC_LOG=info
persistent = true
timeout = 120
"""


def write_spec(directory, text=SPEC_TEXT):
    path = Path(directory) / "job.ini"
    path.write_text(text, encoding="utf-8")
    return path


class LoadSpecTest(unittest.TestCase):
    def test_reads_all_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            job = load_spec(write_spec(tmp))
        self.assertEqual(job.name, "dns-records")
        self.assertEqual(job.unit_stem, "timerforge-dns-records")
        self.assertEqual(job.user, "dnsrec")
        self.assertTrue(job.persistent)
        self.assertEqual(job.timeout, 120)
        self.assertEqual(job.environment["DNSREC_MODE"], "apply")

    def test_missing_file_reports_path(self):
        with self.assertRaises(SpecError) as ctx:
            load_spec("does-not-exist.ini")
        self.assertIn("spec not found", str(ctx.exception))

    def test_missing_required_key(self):
        text = "[job]\nname = dns-records\nschedule = daily\n"
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SpecError) as ctx:
                load_spec(write_spec(tmp, text))
        self.assertIn("command", str(ctx.exception))

    def test_rejects_bad_name(self):
        with self.assertRaises(SpecError):
            build_spec({"name": "DNS Records", "command": "true", "schedule": "daily"})

    def test_rejects_bad_timeout(self):
        values = {"name": "dns-records", "command": "true", "schedule": "daily", "timeout": "0"}
        with self.assertRaises(SpecError):
            build_spec(values)

    def test_environment_rejects_bare_word(self):
        with self.assertRaises(SpecError):
            parse_environment("DNSREC_MODE")


class RenderTest(unittest.TestCase):
    def make_job(self, **overrides):
        values = {
            "name": "dns-records",
            "command": "/usr/bin/python3 -m dnsrec.sync",
            "schedule": "*-*-* 00/15:00:00",
        }
        values.update(overrides)
        return build_spec(values)

    def test_service_contains_exec_start(self):
        text = render_service(self.make_job())
        self.assertIn("Type=oneshot", text)
        self.assertIn("ExecStart=/usr/bin/python3 -m dnsrec.sync", text)
        self.assertIn("TimeoutStartSec=300", text)

    def test_timer_links_service_unit(self):
        text = render_timer(self.make_job())
        self.assertIn("OnCalendar=*-*-* 00/15:00:00", text)
        self.assertIn("Unit=timerforge-dns-records.service", text)
        self.assertIn("WantedBy=timers.target", text)

    def test_persistent_flag_is_opt_in(self):
        self.assertNotIn("Persistent", render_timer(self.make_job()))
        self.assertIn("Persistent=true", render_timer(self.make_job(persistent="true")))

    def test_environment_is_sorted_and_quoted(self):
        text = render_service(self.make_job(environment="B=2, A=hello world"))
        self.assertLess(text.index("Environment=A="), text.index("Environment=B="))
        self.assertIn('Environment=A="hello world"', text)

    def test_write_units_creates_both_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = write_units(self.make_job(), tmp)
            self.assertEqual(
                [path.name for path in paths],
                ["timerforge-dns-records.service", "timerforge-dns-records.timer"],
            )
            for path in paths:
                self.assertTrue(path.is_file())


if __name__ == "__main__":
    unittest.main()
