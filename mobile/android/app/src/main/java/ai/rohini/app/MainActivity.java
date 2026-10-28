package ai.rohini.app;

import android.content.pm.ApplicationInfo;
import android.os.Bundle;
import android.view.WindowManager;
import android.webkit.WebView;
import androidx.activity.OnBackPressedCallback;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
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

    // Back goes back in history; the app exits only when there is no history (home screen).
    getOnBackPressedDispatcher()
        .addCallback(
            this,
            new OnBackPressedCallback(true) {
              @Override
              public void handleOnBackPressed() {
                WebView webView = getBridge().getWebView();
                if (webView != null && webView.canGoBack()) {
                  webView.goBack();
                } else {
                  finish();
                }
              }
            });
  }
}
