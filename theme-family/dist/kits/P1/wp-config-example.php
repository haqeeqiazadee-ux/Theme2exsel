<?php
// Envision Connect (P1) site kit: add to wp-config.php ABOVE "That's all, stop editing!".
// Server-side only. Never commit real secrets; this file holds placeholders.
define( 'T2XB_SITE_ID', 'P1' );          // selects config/sites/P1.json in the bridge plugin
define( 'T2XB_MODE', 'production' );        // 'preview' only on a non-production staging site (labelled example data)
// define( 'T2XB_SECRET_P1', '<64 random hex characters>' );  // signs download links; defaults to a value derived from the auth salt
// Backend contracts are PROPOSED_NOT_BACKEND_VERIFIED and unconfigured. Set an endpoint only after its
// owner publishes and verifies the contract (theme-family/plugins/theme2exsel-platform-bridge/config/module-contracts.json):
// define( 'T2XB_ENDPOINT_IDENTITY_RESOLVE', 'https://<owner-provided>' );
