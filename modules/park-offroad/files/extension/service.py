"""Park auto-offroad: offroad after a genuine park, auto when gear leaves P."""
import time

from openpilot.common.params import Params
from openpilot.starpilot.drive_state.owner import DriveStateOwner, Rejected
from openpilot.starpilot.storage import starpilot_storage_root

GEAR_BUS = 0
TOYOTA_GEAR_ADDR = 295  # 0x127 GEAR_PACKET / GEAR_PACKET_HYBRID, pt bus
FORD_GEAR_ADDR = 90     # 0x5A Gear_Shift_by_Wire_FD1, CANFD pt bus
PARK = 0                # P on both DBCs
DWELL_S = 3.0
VEGO_MAX = 0.5

_params = None
_owner = None
_gear = None
_v_ego = None
_enabled = None
_onroad = None
_park_since = None
_tried = False


def _drive():
  global _params, _owner
  if _owner is None:
    _params = Params()
    _owner = DriveStateOwner(_params, starpilot_storage_root() / "drive-state")
  return _params, _owner


def _session_id(params):
  session = params.get("DriveStateSession")
  sid = session.get("id") if isinstance(session, dict) else None
  return str(sid) if sid is not None else None


def _parked():
  return _gear == PARK and _v_ego is not None and abs(_v_ego) < VEGO_MAX and _enabled is False


def _enter(context):
  global _tried
  params, owner = _drive()
  sid = _session_id(params)
  if sid is None:
    return
  if context.state.get("forced_sid") == sid:
    _tried = True
    return
  try:
    snap = owner.snapshot()
    if not snap.available:
      return
    _tried = True
    if snap.mode != "auto":
      return
    # override_allowed True: we vouch for parked/disengaged evidence.
    req = owner.request("offroad", expected_revision=snap.revision,
                        authorized=lambda: True, override_allowed=lambda: True)
  except Rejected:
    return
  if req.available and req.mode == "offroad":
    context.state["forced_sid"] = sid
    context.save()


def _release(context):
  claimed = context.state.get("forced_sid")
  if not claimed:
    return
  params, owner = _drive()
  sid = _session_id(params)
  if sid != claimed:
    context.state.pop("forced_sid", None)
    context.save()
    return
  if _gear is None or _gear == PARK:
    return
  try:
    snap = owner.snapshot()
    if snap.available and snap.mode == "offroad":
      owner.request("auto", expected_revision=snap.revision,
                    authorized=lambda: True, override_allowed=lambda: False)
  except Rejected:
    return
  context.state.pop("forced_sid", None)
  context.save()


def _step(context):
  global _park_since, _tried
  now = time.monotonic()
  if _parked():
    if _park_since is None:
      _park_since = now
  else:
    _park_since = None
    _tried = False

  _release(context)
  if (not context.state.get("forced_sid") and _onroad is not False and
      _park_since is not None and not _tried and (now - _park_since) >= DWELL_S):
    _enter(context)


def _view(context):
  if context.state.get("forced_sid"):
    value = "Offroad"
  elif _park_since is not None:
    value = "Parked"
  elif _onroad is False:
    value = "Offroad"
  else:
    value = "Watching"
  bits = []
  if _gear is not None:
    bits.append("P" if _gear == PARK else "gear %s" % _gear)
  if _v_ego is not None:
    bits.append("%.1f m/s" % _v_ego)
  return {"value": value, "detail": " ".join(bits)[:128]}


def handle(event, data, context):
  global _onroad, _v_ego, _enabled, _gear
  data = data or {}
  if event == "onroad":
    _onroad = True
  elif event == "offroad":
    _onroad = False
  elif event == "vehicle" and "vEgo" in data:
    _v_ego = float(data["vEgo"])
  elif event == "controls" and "enabled" in data:
    _enabled = bool(data["enabled"])
  elif event == "can":
    for frame in data.get("frames") or ():
      addr = frame.get("address")
      if frame.get("bus") == GEAR_BUS and addr in (TOYOTA_GEAR_ADDR, FORD_GEAR_ADDR):
        raw = bytes.fromhex(str(frame.get("data") or "").replace(" ", ""))
        if addr == TOYOTA_GEAR_ADDR and len(raw) >= 6:
          # GEAR 47|4@0+ Motorola: high nibble of byte 5.
          _gear = (raw[5] >> 4) & 0xF
        elif addr == FORD_GEAR_ADDR and len(raw) >= 7:
          # TrnRng_D_RqGsm 51|4@0+ Motorola: low nibble of byte 6.
          _gear = raw[6] & 0xF
  _step(context)
  return _view(context)
