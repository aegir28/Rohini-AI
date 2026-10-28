package ai.rohini.app;

import android.content.Intent;
import android.content.pm.ApplicationInfo;
import android.net.Uri;
import android.os.Bundle;
import android.view.View;
import android.view.WindowManager;
import android.webkit.WebSettings;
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
    getWindow().setFlags(WindowManager.LayoutParams.FLAG_SECURE, WindowManager.LayoutParams.FLAG_SECURE);
    super.onCreate(savedInstanceState);

    // WebView debugging only in debug builds; always off in release. (Read from the app's own flags: newer Android
    // build tools no longer generate BuildConfig unless asked.)
    boolean isDebugBuild = (getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0;
    WebView.setWebContentsDebuggingEnabled(isDebugBuild);

    // Text follows the phone's font size setting (capped so a huge setting does not break the layout). The activity is
    // recreated when the setting changes, so reading it here is enough.
    WebView webView = getBridge().getWebView();
    if (webView != null) {
      float fontScale = getResources().getConfiguration().fontScale;
      webView.getSettings().setTextZoom(Math.round(Math.max(0.85f, Math.min(fontScale, 1.6f)) * 100));
      webView.getSettings().setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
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
