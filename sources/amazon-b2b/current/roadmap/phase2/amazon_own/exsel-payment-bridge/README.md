# Exsel Payment Bridge

This WooCommerce plugin packages the existing, reviewed `ff-amz-*` payment files
byte for byte. Build with `python build.py` and install the ZIP from `dist/`.
The theme owns all customer-facing layout and styling. The plugin owns payment
eligibility, country policy, events and gateway registration.

It is dark until the relevant `wp-config.php` constants are set. POD needs
`FF_POD_ENABLED`, `FF_POD_ENGINE_URL`, `FF_POD_ENGINE_HMAC` and the country
policy. No constant or URL is bundled in the ZIP. The old checkout policy's
fixed two-decimal rounding is disabled for HUF and unsupported currencies.
The direct `/prepaid/intent` rail still needs a separate, reviewed checkout
gateway and deployed engine; this bridge does not represent it as live.
