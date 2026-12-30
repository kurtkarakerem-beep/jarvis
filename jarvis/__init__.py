import sys

if sys.platform == "darwin":      # Windows kitaplıklarının yerini Mac katmanı alır
    from . import mac
    mac.install()
