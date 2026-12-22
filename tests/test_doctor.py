"""The advice must match the situation. Also runs the real check-up on this PC."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from stay_here import doctor, net
base = dict(service=True, usb=True, usb_paired=True, ios="27.2.1", dev_mode=True, wifi_enabled=True, wifi_paired=True, phones=1)
def bad(**k): return [c.title for c in doctor.judge(**(base | k)) if c.state == doctor.BAD]
assert bad() == []
none = dict(usb=False, usb_paired=False, ios=None, dev_mode=None, wifi_enabled=None, wifi_paired=False, phones=0)
assert "خدمة أبل" in bad(**none, service=False)[0] and len(bad(**none, service=False)) == 1
assert "بالكابل" in bad(**none)[0]
assert "واثق" in bad(usb_paired=False, dev_mode=None, wifi_paired=False)[0]
assert "Developer Mode" in bad(dev_mode=False)[0]
assert "17.1" in bad(ios="17.1")[0] and bad(ios="18.5") == []
assert bad(**(none | dict(wifi_paired=True, ios="27.0", dev_mode=True))) == [], "Wi-Fi alone is enough"
for k in ({}, none, dict(dev_mode=False), dict(usb_paired=False)):
    assert all(c.fix for c in doctor.judge(**(base | k)) if c.state == doctor.BAD)
import os
assert len(net.neighbours("192.168.1.5")) == (0 if os.environ.get("STAY_HERE_NO_SCAN") else 253) and net.neighbours("8.8.8.8") == net.neighbours(None) == net.neighbours("127.0.0.1") == []
t = time.time()
for c in doctor.examine(): print(c.state, c.title)
print("check-up took %.1fs" % (time.time() - t)); print("doctor OK")
