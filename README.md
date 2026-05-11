# endcord-gateway-fix

An [endcord](https://github.com/SparkLost/endcord) extension that fixes gateway stability issues.

## Installation

Clone or copy this repository into `~/.local/share/endcord/Extensions/`:

```
~/.local/share/endcord/Extensions/endcord_gateway_fix/
└── endcord_gateway_fix.py
```

## Requirements

- endcord 1.4.2

## Fixes

### Gateway crash on reconnect

Guards `gateway.send` against `ws=None` during reconnect. Without this, a pending send during reconnect throws `AttributeError: 'NoneType' object has no attribute 'send'`, crashing the gateway thread.

### DM reconnect loop

Prevents `subscribe()` from sending Discord an op 13 (DM subscribe) with a null channel ID. This can happen when a reconnect occurs before any channel is selected, and causes Discord to immediately close the socket, triggering another reconnect in a loop.

### Reconnect rate limiter

If more than 4 reconnects occur within 10 seconds, the extension pauses for 30 seconds before allowing further reconnects. This breaks any reconnect loop that slips through the other fixes.

## License

GPL-3.0
