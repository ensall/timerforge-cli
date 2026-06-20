# timerforge-cli

Render a matched systemd service and timer pair from one small INI job spec.
Each spec names the command, the OnCalendar schedule, and optional user,
working directory, environment overrides, and timeout; the parser rejects
anything it cannot render instead of guessing.

    python -m timerforge.cli jobs/dns-records.ini --out units/

That writes `timerforge-<job>.service` and `timerforge-<job>.timer` into the
output directory and prints both paths. Enable the timer with
`systemctl enable --now timerforge-<job>.timer` once the files are installed
under `/etc/systemd/system`.

Tests:

    python -m unittest discover -s tests -v
