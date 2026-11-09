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
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.core.view.WindowInsetsControllerCompat;
import com.getcapacitor.BridgeActivity;
import org.json.JSONObject;

public class MainActivity extends BridgeActivity {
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
                      if (view.canGoBack()) {
                        view.goBack();
                      } else {
                        finish();
                      }
                    });
              }
            });
  }
}
