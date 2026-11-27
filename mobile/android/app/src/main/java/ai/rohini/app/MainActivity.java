package ai.rohini.app;

import android.content.Intent;
import android.content.pm.ApplicationInfo;
import android.net.Uri;
import android.os.Bundle;
import android.print.PrintAttributes;
import android.print.PrintDocumentAdapter;
import android.print.PrintManager;
import android.view.View;
import android.view.WindowManager;
import android.webkit.WebSettings;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import androidx.activity.OnBackPressedCallback;
import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.core.view.WindowInsetsControllerCompat;
import com.getcapacitor.BridgeActivity;
import java.util.regex.Pattern;
import org.json.JSONObject;

public class MainActivity extends BridgeActivity {
  /** True for the screens the app starts on: Home, welcome and the sign-in pages (with or without a trailing slash). */
  static boolean isRootScreen(String url) {
    if (url == null) return true;
    String path = Uri.parse(url).getPath();
    if (path == null) return true;
    while (path.length() > 1 && path.endsWith("/")) path = path.substring(0, path.length() - 1);
    return path.isEmpty()
        || path.equals("/")
        || path.equals("/home")
        || path.equals("/welcome")
        || path.equals("/login")
        || path.equals("/signup");
  }

  /**
   * "Save as PDF" inside the app. An Android WebView ignores window.print(), so the report's print page calls this
   * (window.RohiniNative.printPage) and Android's own print service opens: the person saves a real PDF or shares it.
   * It needs no permission and no plugin. Only the app's own pages are ever loaded in this WebView (every link to
   * another site opens in the phone's browser), so only they can reach it.
   */
  private final class NativePrintBridge {
    @JavascriptInterface
    public void printPage(final String jobName) {
      final String name =
          (jobName == null || jobName.trim().isEmpty()) ? "Rohini AI report" : jobName.trim();
      runOnUiThread(
          () -> {
            WebView view = getBridge() != null ? getBridge().getWebView() : null;
            PrintManager printManager = (PrintManager) getSystemService(PRINT_SERVICE);
            if (view == null || printManager == null) return;
            PrintDocumentAdapter adapter = view.createPrintDocumentAdapter(name);
            printManager.print(name, adapter, new PrintAttributes.Builder().build());
          });
    }
  }

  private PlayBilling billing;

  /**
   * Google Play Billing for the report plans (see PlayBilling). The page calls window.RohiniBilling.request(id, method, json)
   * and gets the answer back as window.__rohiniBillingReply(id, json). Only the app's own pages can reach it. It does
   * nothing until the page asks, and the page asks only in a build made with Google Play Billing on.
   */
  private final class NativeBillingBridge {
    @JavascriptInterface
    public void request(final String id, final String method, final String argsJson) {
      runOnUiThread(
          () -> {
            if (billing == null) {
              billing = new PlayBilling(MainActivity.this, MainActivity.this::replyToPage);
            }
            billing.handle(id, method, argsJson);
          });
    }
  }

  private PushNotifications push;

  /** Android's own "allow notifications?" dialog (Android 13+). Its answer goes straight to PushNotifications. */
  private final ActivityResultLauncher<String> notificationPermission =
      registerForActivityResult(
          new ActivityResultContracts.RequestPermission(),
          granted -> {
            if (push != null) push.onPermissionResult(granted);
          });

  /**
   * "Your summary is ready" notifications (see PushNotifications). The page calls window.RohiniPush.request(id, method,
   * json) and gets the answer back as window.__rohiniPushReply(id, json). Only the app's own pages can reach it. It does
   * nothing until the page asks, and the page asks only when the person turns notifications on (or at start, silently,
   * if they already did).
   */
  private final class NativePushBridge {
    @JavascriptInterface
    public void request(final String id, final String method, final String argsJson) {
      runOnUiThread(
          () -> {
            if (push == null) {
              push =
                  new PushNotifications(
                      MainActivity.this,
                      MainActivity.this::replyToPush,
                      () -> notificationPermission.launch(android.Manifest.permission.POST_NOTIFICATIONS));
            }
            push.handle(id, method, argsJson);
          });
    }
  }

  private void replyToPush(String requestId, JSONObject answer) {
    final WebView view = getBridge() != null ? getBridge().getWebView() : null;
    if (view == null) return;
    final String script =
        "window.__rohiniPushReply&&window.__rohiniPushReply("
            + JSONObject.quote(requestId)
            + ","
            + JSONObject.quote(answer.toString())
            + ");";
    runOnUiThread(() -> view.evaluateJavascript(script, null));
  }

  private static final Pattern CASE_ID =
      Pattern.compile("^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$");

  /**
   * Opens what a tapped notice is about. Firebase puts the notice's data in the intent extras when the person taps it.
   *
   * <p>"Summary is ready" (kind summary_ready): only a well-formed case id is handed to the page (which still checks it
   * belongs to the signed-in account).
   *
   * <p>Appointment and visit notices (kind visit_notice): the data carries target_kind and target_id only (never a name or
   * anything about health). A booking notice opens /appointments?booking=ID and a clinic request notice opens
   * /clinic?request=ID. This code builds the path itself from a well-formed UUID, so nothing the notice says can steer the
   * page anywhere else; the page checks the path again against the same two shapes, and the screen behind it checks the
   * booking belongs to the signed-in account. Needs a device test (see company/engineering/visit-flow-phone-test.md).
   *
   * <p>Either way the extras are removed so the tap is used once.
   */
  private void deliverPushOpen(Intent intent) {
    if (intent == null || intent.getExtras() == null) return;
    final String kind = intent.getStringExtra("kind");
    final String script;
    if ("summary_ready".equals(kind)) {
      final String caseId = intent.getStringExtra("case_id");
      if (caseId == null || !CASE_ID.matcher(caseId).matches()) return;
      intent.removeExtra("case_id");
      script =
          "window.__rohiniOpenCaseId=" + JSONObject.quote(caseId) + ";window.dispatchEvent(new Event('rohini-open-case'));";
    } else if ("visit_notice".equals(kind)) {
      final String path = visitNoticePath(intent.getStringExtra("target_kind"), intent.getStringExtra("target_id"));
      if (path == null) return;
      intent.removeExtra("target_id");
      intent.removeExtra("target_kind");
      script =
          "window.__rohiniOpenPath=" + JSONObject.quote(path) + ";window.dispatchEvent(new Event('rohini-open-path'));";
    } else {
      return;
    }
    final WebView view = getBridge() != null ? getBridge().getWebView() : null;
    if (view == null) return;
    // The page may still be loading when the app is started by the tap, so the hand-over is repeated; the page uses it once.
    for (long delay : new long[] {0, 1500, 4000}) {
      view.postDelayed(() -> view.evaluateJavascript(script, null), delay);
    }
  }

  /** The in-app path for a visit notice, or null when the target is not a well-formed booking or request id. */
  static String visitNoticePath(String targetKind, String targetId) {
    if (targetKind == null || targetId == null || !CASE_ID.matcher(targetId).matches()) return null;
    if ("booking".equals(targetKind)) return "/appointments?booking=" + targetId;
    if ("clinic_request".equals(targetKind)) return "/clinic?request=" + targetId;
    return null;
  }

  private void replyToPage(String requestId, JSONObject answer) {
    final WebView view = getBridge() != null ? getBridge().getWebView() : null;
    if (view == null) return;
    final String script =
        "window.__rohiniBillingReply&&window.__rohiniBillingReply("
            + JSONObject.quote(requestId)
            + ","
            + JSONObject.quote(answer.toString())
            + ");";
    runOnUiThread(() -> view.evaluateJavascript(script, null));
  }

  @Override
  public void onDestroy() {
    if (billing != null) billing.destroy();
    super.onDestroy();
  }

  /** Hands Google's return link (ai.rohini.app://auth/callback?code=...) to the page, which finishes the sign-in. */
  private void deliverAuthLink(Intent intent) {
    if (intent == null || intent.getData() == null) return;
    Uri data = intent.getData();
    if (!"ai.rohini.app".equals(data.getScheme()) || !"auth".equals(data.getHost())) return;
    final String script =
        "window.__rohiniAuthUrl=" + JSONObject.quote(data.toString()) + ";window.dispatchEvent(new Event('rohini-auth'));";
    final WebView view = getBridge() != null ? getBridge().getWebView() : null;
    if (view == null) return;
    // The page may still be loading when the app is started by the link, so the hand-over is repeated; the page uses it once.
    for (long delay : new long[] {0, 1500, 4000}) {
      view.postDelayed(() -> view.evaluateJavascript(script, null), delay);
    }
  }

  @Override
  protected void onNewIntent(Intent intent) {
    super.onNewIntent(intent);
    deliverAuthLink(intent);
    deliverPushOpen(intent);
  }

  @Override
  public void onCreate(Bundle savedInstanceState) {
    // Every screen can show health records, so the whole window is secure from the first frame: no screenshots, no screen
    // recording, and a blank preview in the recent-apps list. (The sign-in and information screens share the window.)
    // Debug builds (testing only) leave the window capturable so testers can send screenshots; a release build is
    // never debuggable, so it is always secure. (Read from the app's own flags: newer Android build tools no longer
    // generate BuildConfig unless asked.)
    boolean isDebugBuild = (getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0;
    if (!isDebugBuild) {
      getWindow().setFlags(WindowManager.LayoutParams.FLAG_SECURE, WindowManager.LayoutParams.FLAG_SECURE);
    }
    super.onCreate(savedInstanceState);

    // WebView debugging only in debug builds; always off in release.
    WebView.setWebContentsDebuggingEnabled(isDebugBuild);

    // Text follows the phone's font size setting (capped so a huge setting does not break the layout). The activity is
    // recreated when the setting changes, so reading it here is enough.
    WebView webView = getBridge().getWebView();
    if (webView != null) {
      float fontScale = getResources().getConfiguration().fontScale;
      webView.getSettings().setTextZoom(Math.round(Math.max(0.85f, Math.min(fontScale, 1.6f)) * 100));
      webView.getSettings().setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
      webView.addJavascriptInterface(new NativePrintBridge(), "RohiniNative");
      webView.addJavascriptInterface(new NativeBillingBridge(), "RohiniBilling");
      webView.addJavascriptInterface(new NativePushBridge(), "RohiniPush");
    }

    // Draw behind the bars (Android 15+ does this anyway) and give the page exactly the room that is left: below the
    // status bar, above the navigation bar and ABOVE THE KEYBOARD, so the message box is never covered.
    WindowCompat.setDecorFitsSystemWindows(getWindow(), false);
    View content = findViewById(android.R.id.content);
    ViewCompat.setOnApplyWindowInsetsListener(
        content,
        (view, windowInsets) -> {
          Insets bars =
              windowInsets.getInsets(
                  WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout());
          Insets ime = windowInsets.getInsets(WindowInsetsCompat.Type.ime());
          view.setPadding(bars.left, bars.top, bars.right, Math.max(bars.bottom, ime.bottom));
          return WindowInsetsCompat.CONSUMED;
        });
    // The bars sit on the app's dark background, so their icons are light.
    WindowInsetsControllerCompat bars = WindowCompat.getInsetsController(getWindow(), content);
    bars.setAppearanceLightStatusBars(false);
    bars.setAppearanceLightNavigationBars(false);

    deliverAuthLink(getIntent());
    deliverPushOpen(getIntent());

    // Back closes an open dialog or sheet first (the page knows which are open), then goes back in history, and exits
    // only from the first screen.
    getOnBackPressedDispatcher()
        .addCallback(
            this,
            new OnBackPressedCallback(true) {
              @Override
              public void handleOnBackPressed() {
                final WebView view = getBridge().getWebView();
                if (view == null) {
                  finish();
                  return;
                }
                view.evaluateJavascript(
                    "(function(){try{return !!(window.__closeTopOverlay&&window.__closeTopOverlay())}catch(e){return false}})()",
                    value -> {
                      if ("true".equals(value)) return;
                      // Home, and the sign-in screens, are where the app starts: back leaves the app from there,
                      // never walks back into the sign-in or welcome page left in the history.
                      if (isRootScreen(view.getUrl())) {
                        finish();
                      } else if (view.canGoBack()) {
                        view.goBack();
                      } else {
                        finish();
                      }
                    });
              }
            });
  }
}
