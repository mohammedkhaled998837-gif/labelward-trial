"""Shared test base: one pinned day for the whole suite.

The tests record payments, returns, deliveries and other actual
events dated through 2027. The program refuses an actual-event date
after today, so the suite pins the one ``labelward.store_common.today``
function to a day after every recorded test date. The pin lives only
here, inside the tests, as a mock: the program has no environment
variable or setting that moves today, and outside the tests today()
is the real calendar day.

Money-seven tests opt out and run on the real day, so a payment
dated tomorrow is refused for real there.
"""

from datetime import date
from unittest import mock

from labelward import store_common

PINNED_TODAY = date(2030, 1, 1)

_pin = mock.patch.object(store_common, "today", lambda: PINNED_TODAY)
_pin.start()
