def handler(next_call, settings, *args, **kwargs):
  if not settings.get("active"):
    return next_call(*args, **kwargs)

  ret = next_call(*args, **kwargs)
  ret.vEgoCluster = ret.vEgo * (settings.get("scale", 104) / 100.0)
  return ret
