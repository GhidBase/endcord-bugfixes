import logging
import time

EXT_NAME = "Gateway Fix"
EXT_VERSION = "1.1.0"
EXT_ENDCORD_VERSION = "1.4.2"
EXT_DESCRIPTION = "Guards gateway.send against ws=None; prevents op-13 with null channel; rate-limits reconnect loops."

logger = logging.getLogger(__name__)

_RECONNECT_WINDOW = 10   # seconds
_RECONNECT_LIMIT = 4     # max reconnects allowed in that window before cooling down
_RECONNECT_COOLDOWN = 30 # seconds to pause when limit is hit


class Extension:
    def __init__(self, app):
        self.app = app
        self._reconnect_times = []

    def on_main_start(self):
        gateway = self.app.gateway
        _orig_send = gateway.send
        _orig_subscribe = gateway.subscribe

        def _safe_send(request):
            if not gateway.ws:
                return
            _orig_send(request)

        def _safe_subscribe(channel_id, guild_id):
            # op 13 (DM subscribe) with a null channel_id causes Discord to close
            # the socket, which triggers an immediate reconnect loop.
            if not guild_id and not channel_id:
                logger.debug("gateway_fix: skipping subscribe — no channel selected")
                return
            _orig_subscribe(channel_id, guild_id)

        gateway.send = _safe_send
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
