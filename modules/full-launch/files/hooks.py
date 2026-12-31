from opendbc.car.toyota.values import CAR, ToyotaFlags


def handler(next_call, settings, *args, **kwargs):
  if not settings.get("active"):
    return next_call(*args, **kwargs)

  ret = next_call(*args, **kwargs)
  candidate = args[1]
  fingerprint = args[2]
  if candidate != CAR.TOYOTA_CAMRY:
    return ret

  from opendbc.car.toyota.radar_filter import hardware_supported as radar_filter_supported
  if radar_filter_supported(candidate, fingerprint) and not (ret.flags & ToyotaFlags.RAISED_ACCEL_LIMIT.value):
    ret.flags |= ToyotaFlags.RAISED_ACCEL_LIMIT.value
    if ret.flags & ToyotaFlags.HYBRID.value:
      ret.longitudinalActuatorDelay = 0.05
  return ret
