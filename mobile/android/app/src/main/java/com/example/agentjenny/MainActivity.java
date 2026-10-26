package com.example.agentjenny;

import android.os.Bundle;
import android.webkit.WebView;
import androidx.activity.OnBackPressedCallback;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
  @Override
  public void onCreate(Bundle savedInstanceState) {
    super.onCreate(savedInstanceState);

    // WebView debugging only in debug builds; always off in release.
    WebView.setWebContentsDebuggingEnabled(BuildConfig.DEBUG);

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
