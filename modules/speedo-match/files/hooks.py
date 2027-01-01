from opendbc.car.toyota.values import CAR


def handler(next_call, settings, *args, **kwargs):
  if not settings.get("active"):
    return next_call(*args, **kwargs)

  ret = next_call(*args, **kwargs)
  if args[0].CP.carFingerprint == CAR.TOYOTA_CAMRY:
    ret.vEgoCluster = ret.vEgo * 1.04
  return ret
