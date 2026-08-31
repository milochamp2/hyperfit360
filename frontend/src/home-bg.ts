// The shopfront at night, used as the Home page background.
//
// Metro resolves require() at build time, so this file must exist. It is
// resized to 1600px tall and saved as progressive JPEG (~235KB).
//
// The two interior shots (gym-floor.jpg, gym-hub.jpg) are still in assets and
// unreferenced — Metro only bundles what is required, so they cost nothing.

export const GYM_FRONT = require("@/assets/images/gym-front.jpg");
