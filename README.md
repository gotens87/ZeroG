# gotens87 ZeroG modules

ZeroG modules for StarPilot. Add this source in Galaxy:

    gotens87/ZeroG

or `gotens87` alone, which opens the same repo.

| Module | What it does |
| --- | --- |
| [Tailscale](modules/tailscale) | Tailscale status in Galaxy with one Get online button. Parked only. |
| [Park Offroad](modules/park-offroad) | Go offroad once genuinely parked, back to auto when gear leaves P. For commas that stay powered in park. |
| [Reboot After Drive](modules/deferred-reboot) | A restart requested while engaged waits, then reboots after you disengage. |
| [Speedo Match](modules/speedo-match) | Match the comma speed readout to the Camry dash. |
| [Full Launch](modules/full-launch) | Restore the 2.0 m/s2 launch accel limit on a radar-filter Camry. |

Reboot After Drive is a system package, so every ZeroG apply while it is installed rebuilds the slot with Cython, about 15 to 20 minutes on a C3. Do it parked on power.

Make your own: [HOWTO.md](HOWTO.md) and [instructions for your AI agent](ZEROG_AGENT.md).

## Versioning

`YYYY.MMDD.N`: release date, then same-day release count. First release of a day is `2027.101.1`, a same-day fix is `2027.101.2`. All numeric, no suffixes: Galaxy treats hyphenated versions as prereleases. Bump only the module you changed, with that change's date; do not restamp unchanged modules.

## License

Original work here (`modules/`, this README, `zerog.json`) is under the
[MIT + No Capture License 1.1](LICENSE), source-available, not OSI open source.

The ZeroG tooling files copied from [firestar5683/ZeroG](https://github.com/firestar5683/ZeroG)
(`catalog.py`, `zerog.py`, `studio.py`, `studio.html`, `HOWTO.md`, `ZEROG_AGENT.md`,
`tests/`) are not covered by that license and remain under their original terms.
