import logging
import time

EXT_NAME = "Gateway Fix"
EXT_VERSION = "1.3.1"
EXT_ENDCORD_VERSION = "1.4.2"
EXT_DESCRIPTION = "Guards gateway.send against ws=None; prevents op-13 with null channel; blocks op-41 and QOS heartbeat that cause 4002 loops; rate-limits reconnect loops."
EXT_SOURCE = "https://github.com/GhidBase/endcord-bugfixes"

logger = logging.getLogger(__name__)

_RECONNECT_WINDOW = 10   # seconds
_RECONNECT_LIMIT = 4     # max reconnects allowed in that window before cooling down
_RECONNECT_COOLDOWN = 30 # seconds to pause when limit is hit


class Extension:
    def __init__(self, app):
        self.app = app
        self._reconnect_times = []

        # Wrap gateway.send here in __init__, not on_main_start.
        # The heartbeat thread fires op 41 immediately after READY is processed,
        # which happens before on_main_start runs. Wrapping early ensures the
        # filter is in place before the first heartbeat fires.
        gateway = app.gateway
        _orig_send = gateway.send

        def _safe_send(request):
            if not gateway.ws:
                return
            op = request.get("op")
            # Op 41 (time-spent analytics) fires immediately on every connection due to a
            # time_spent_event_time initialization quirk, and Discord rejects it with 4002.
            if op == 41:
                logger.debug("gateway_fix: suppressed op 41 (time-spent event)")
                return
            # QOS heartbeat format {"op":1,"d":{"seq":...,"qos":...}} is non-standard and
            # causes 4002. Normalize to the standard {"op":1,"d":seq_int} format.
            if op == 1 and isinstance(request.get("d"), dict):
                request = {"op": 1, "d": request["d"].get("seq")}
                logger.debug("gateway_fix: normalized QOS heartbeat to standard format")
            _orig_send(request)

        gateway.send = _safe_send

    def on_main_start(self):
        gateway = self.app.gateway
        _orig_subscribe = gateway.subscribe

        def _safe_subscribe(channel_id, guild_id):
            # op 13 (DM subscribe) with a null channel_id causes Discord to close
            # the socket, which triggers an immediate reconnect loop.
            if not guild_id and not channel_id:
                logger.debug("gateway_fix: skipping subscribe — no channel selected")
                return
            _orig_subscribe(channel_id, guild_id)

        gateway.subscribe = _safe_subscribe

    def on_reconnect(self):
        now = time.monotonic()
        # Drop timestamps outside the window
        self._reconnect_times = [t for t in self._reconnect_times if now - t < _RECONNECT_WINDOW]
        self._reconnect_times.append(now)
        if len(self._reconnect_times) >= _RECONNECT_LIMIT:
            logger.warning(
                f"gateway_fix: {_RECONNECT_LIMIT} reconnects in {_RECONNECT_WINDOW}s — "
                f"waiting {_RECONNECT_COOLDOWN}s before next"
            )
            time.sleep(_RECONNECT_COOLDOWN)
            self._reconnect_times.clear()
