# Libria for iOS

The Flutter app uses Libria's existing Flask API for accounts, catalogue search,
personalised recommendations, reading shelves, preferences and cover recognition.
It targets iOS 13 and later. The iOS Runner and CocoaPods configuration are in
`ios/`. Flutter 3.38.9 and the committed dependency lockfile are used by CI.

## Configure the server

Apply the Flask migrations and populate the catalogue using the [backend setup](../README.md).
Configure a TLS endpoint that the iPhone can reach and trust. A deployed HTTPS
host or a development reverse proxy with a trusted certificate works. Verify
that Safari on the phone can open `/api/v1/openapi.json` on that host.
Use the complete address ending in `/api/v1` for `LIBRIA_API_URL`.
On a physical phone, loopback addresses point to the phone itself.

The URL is supplied at build time. Access tokens are issued by Flask after login
and saved in the iOS Keychain under a key scoped to the backend URL. A private
401 clears the session and returns the reader to sign-in. Connection failures
preserve the session and allow retry. Signing out requires a connection so the
server can revoke the device token. [API contract](../docs/openapi.json)

## Develop and test on Windows

Install Flutter 3.38.9, or use the SDK installed for this workspace. From the
`mobile` directory in PowerShell:

```powershell
$flutter = "$env:LOCALAPPDATA\LibriaTools\flutter\bin\flutter.bat"
& $flutter pub get --enforce-lockfile
& $flutter analyze
& $flutter test
```

The default suite checks onboarding and sign-in, session expiry, Top-5/Top-10
selection, recommendation explanations, shelf updates and the camera entry
points. It also checks camera denial, cancelled selections, explicit scan
confirmation and navigation at compact phone and iPad sizes. The opt-in
contract test launches an isolated Flask server using a fresh
in-memory database. It exercises the real Dart HTTP client, including token
revocation, catalogue queries and preferences. Run it with the backend Python
interpreter. For real OCR, provide a PNG front cover of *The Hobbit* and an
English PaddleOCR model cache. The test verifies the returned ISBN and confirms
that candidate through the API.

```powershell
$python = (Resolve-Path ..\.venv\Scripts\python.exe).Path
& $flutter test test/flask_test.dart "--dart-define=TEST_PYTHON=$python"
# Optional live recognition using the project's verification photograph
& $python -c "from PIL import Image; im=Image.open('../the-hobbit.jpg'); im.thumbnail((1600,1600)); im.save('../instance/mobile-hobbit.png')"
$env:PADDLE_PDX_CACHE_HOME = (Resolve-Path ../instance/paddlex).Path
$cover = (Resolve-Path ../instance/mobile-hobbit.png).Path
& $flutter test test/flask_test.dart "--dart-define=TEST_PYTHON=$python" "--dart-define=TEST_COVER=$cover"
```

## Generate an iOS build with Codemagic

The repository-root [Codemagic configuration](../codemagic.yaml) defines two
manually launched macOS workflows. Both resolve the lockfile, run static
analysis and run the Flutter tests before building. [Codemagic Flutter guide](https://docs.codemagic.io/yaml-quick-start/building-a-flutter-app/)

1. Connect the repository to your Codemagic account and select the YAML configuration.
2. Create the environment group `libria_backend` with `LIBRIA_API_URL` set to the
   device-accessible HTTPS API root. Use your own backend hostname.
3. Run **Libria iOS simulator** to compile the app, launch it on a cloud iPhone
   simulator and produce `libria-simulator.zip`. On a Mac,
   extract the archive and install `Runner.app` on a booted simulator using
   `xcrun simctl install booted Runner.app`.
4. For TestFlight distribution, register your Apple bundle identifier, add the
   distribution certificate and matching App Store provisioning profile to
   Codemagic, and ensure the profile supports the app's Keychain entitlement.
   The project uses `org.libria.libria` as its initial identifier. If your team
   uses a different identifier, update the Runner and RunnerTests bundle IDs in
   `ios/Runner.xcodeproj/project.pbxproj` and both workflows together.
5. Run **Libria signed iOS archive** to create an IPA. Download the artifact and
   upload it to your team's App Store Connect account when ready for TestFlight.

On a Mac with Xcode and CocoaPods, the equivalent development command is
`flutter run -d DEVICE_ID --dart-define=LIBRIA_API_URL=https://YOUR_HOST/api/v1`.
Open `ios/Runner.xcworkspace` to configure the Apple signing team for a device.

## Verify on an iPhone

Sign in, save a favourite, change its reading status and reopen the app to check
Keychain restoration and shelf synchronisation. In **Scan**, choose **Use camera**
or **Choose from Photos**. The app requests access when the reader takes that
action. It previews the chosen cover and uploads a downsized PNG only after the
reader taps **Identify this cover**. Test permission denial, cancellation, an
unmatched cover, and a successful edition confirmation. An upload timeout may
leave a completed scan on the server. Each new upload starts a new scan.

The simulator can exercise photo-library selection. Verify camera capture and
iPhone photo format support on hardware. [Image picker iOS notes](https://pub.dev/packages/image_picker)
