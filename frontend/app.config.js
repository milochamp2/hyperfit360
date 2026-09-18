// app.json holds the app's config; this file only adds what depends on the
// build environment.
//
// Google sign-in on iOS returns to the app through a URL scheme made from the
// iOS client id, so the scheme can only be registered once that id exists.
// Adding the plugin without it fails the build, so until then it is left out
// and the login screen hides the Google button (see GOOGLE_AVAILABLE).
module.exports = ({ config }) => {
  const iosClientId = process.env.EXPO_PUBLIC_GOOGLE_IOS_CLIENT_ID;
  if (!iosClientId) return config;

  // 1234-abcd.apps.googleusercontent.com -> com.googleusercontent.apps.1234-abcd
  const iosUrlScheme = `com.googleusercontent.apps.${iosClientId.replace(/\.apps\.googleusercontent\.com$/, "")}`;
  return {
    ...config,
    plugins: [...(config.plugins || []), ["@react-native-google-signin/google-signin", { iosUrlScheme }]],
  };
};
