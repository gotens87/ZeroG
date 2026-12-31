# gotens87 ZeroG modules

ZeroG modules for StarPilot. Add this source in Galaxy:

    gotens87/ZeroG

or `gotens87` alone, which opens the same repo.

| Module | What it does |
| --- | --- |
| [Tailscale Card](modules/tailscale-card) | Tailscale status in Galaxy with one Get online button. Parked only. |
| [Park auto-offroad](modules/park-offroad) | Go offroad once genuinely parked, back to auto when gear leaves P. For commas that stay powered in park. |
| [Delay Reboot Until Disengaged](modules/reboot-on-disengage) | A restart requested while engaged waits, then reboots after you disengage. |
| [Speed Match](modules/speed-match) | Match the comma speed readout to the Camry dash. |
| [Restore Launch Accel](modules/launch-accel) | Restore the 2.0 m/s2 launch accel limit on a radar-filter Camry. |

Make your own: [HOWTO.md](HOWTO.md) and [instructions for your AI agent](ZEROG_AGENT.md).

## License

Original work here (`modules/`, this README, `zerog.json`) is under the
[MIT + No Capture License 1.1](LICENSE), source-available, not OSI open source.

The ZeroG tooling files copied from [firestar5683/ZeroG](https://github.com/firestar5683/ZeroG)
(`catalog.py`, `zerog.py`, `studio.py`, `studio.html`, `HOWTO.md`, `ZEROG_AGENT.md`,
`tests/`) are not covered by that license and remain under their original terms.
