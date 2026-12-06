Android APK wrapper note:
This folder is a minimal Android WebView shell. Build with Android Studio/Gradle after setting a deployed HTTPS website URL in MainActivity.java. A local Termux Flask server is not reachable by users when the phone is off. For a distributable APK, deploy the website first, then point the WebView to that HTTPS URL.
