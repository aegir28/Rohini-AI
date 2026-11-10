package ai.rohini.app;

import android.Manifest;
import android.app.Activity;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.content.pm.PackageManager;
import android.os.Build;
import androidx.core.content.ContextCompat;
import com.google.firebase.messaging.FirebaseMessaging;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * "Your summary is ready" notifications, through Firebase Cloud Messaging. A thin bridge, like PlayBilling: it asks the
 * phone for permission to show notices, hands the page this phone's Firebase token, and forgets the token when the person
 * turns notices off. It decides nothing: the server sends the notice, and only after a review has ended.
 *
 * <p>It does nothing until the page asks. Every answer is a small JSON object with a short status word ("ok", "denied",
 * "unavailable", "error"); Firebase's own error text never reaches the page, and the token is never logged. A build made
 * without google-services.json has no Firebase, and answers "unavailable". All calls come on the main thread.
 */
final class PushNotifications {
  /** Same channel id the server puts on every notice (backend/app/push/fcm.py: CHANNEL_ID). */
  static final String CHANNEL_ID = "summary_ready";

  /** Sends one JSON answer back to the page for the request with this id. */
  interface Reply {
    void send(String requestId, JSONObject answer);
  }

  /** Asks Android's permission dialog (Android 13 and newer); the answer comes back through onPermissionResult. */
  interface PermissionAsker {
    void ask();
  }

  private final Activity activity;
  private final Reply reply;
  private final PermissionAsker asker;
  /** The id of the page's open "enable" request, answered when the person answers the permission dialog. */
  private String pendingEnableId;

  PushNotifications(Activity activity, Reply reply, PermissionAsker asker) {
    this.activity = activity;
    this.reply = reply;
    this.asker = asker;
    createChannel();
  }

  /** The notice's channel must exist before the first notice arrives, or Android files it under "Miscellaneous". */
  private void createChannel() {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return;
    NotificationManager manager = activity.getSystemService(NotificationManager.class);
    if (manager == null) return;
    NotificationChannel channel =
        new NotificationChannel(
            CHANNEL_ID,
            activity.getString(R.string.push_channel_name),
            NotificationManager.IMPORTANCE_DEFAULT);
    channel.setLockscreenVisibility(android.app.Notification.VISIBILITY_PRIVATE);
    manager.createNotificationChannel(channel);
  }

  private boolean permitted() {
    return Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU
        || ContextCompat.checkSelfPermission(activity, Manifest.permission.POST_NOTIFICATIONS)
            == PackageManager.PERMISSION_GRANTED;
  }

  void handle(final String id, String method, String argsJson) {
    try {
      new JSONObject(argsJson == null ? "{}" : argsJson); // the page sends an object; nothing in it is used yet
    } catch (JSONException e) {
      answer(id, status("error"));
      return;
    }
    switch (method == null ? "" : method) {
      case "enable":
        // Asks the person once (Android 13+), then hands over the token.
        if (permitted()) {
          token(id);
        } else if (pendingEnableId == null) {
          pendingEnableId = id;
          asker.ask();
        } else {
          answer(id, status("error"));
        }
        break;
      case "token":
        // Silent: only when permission is already given. Used at app start to keep the server's copy current.
        if (permitted()) {
          token(id);
        } else {
          answer(id, status("denied"));
        }
        break;
      case "disable":
        disable(id);
        break;
      default:
        answer(id, status("error"));
    }
  }

  /** Called with the person's answer to the permission dialog. */
  void onPermissionResult(boolean granted) {
    final String id = pendingEnableId;
    pendingEnableId = null;
    if (id == null) return;
    if (granted) {
      token(id);
    } else {
      answer(id, status("denied"));
    }
  }

  private void token(final String id) {
    try {
      FirebaseMessaging.getInstance()
          .getToken()
          .addOnCompleteListener(
              task -> {
                if (task.isSuccessful() && task.getResult() != null && !task.getResult().isEmpty()) {
                  JSONObject out = status("ok");
                  try {
                    out.put("token", task.getResult());
                  } catch (JSONException ignored) {
                    // a string put cannot fail
                  }
                  answer(id, out);
                } else {
                  answer(id, status("error"));
                }
              });
    } catch (IllegalStateException e) {
      answer(id, status("unavailable")); // no google-services.json in this build: Firebase is not set up
    }
  }

  private void disable(final String id) {
    try {
      FirebaseMessaging.getInstance()
          .deleteToken()
          .addOnCompleteListener(task -> answer(id, status(task.isSuccessful() ? "ok" : "error")));
    } catch (IllegalStateException e) {
      answer(id, status("unavailable"));
    }
  }

  private static JSONObject status(String value) {
    JSONObject out = new JSONObject();
    try {
      out.put("status", value);
    } catch (JSONException ignored) {
      // a string put cannot fail
    }
    return out;
  }

  private void answer(String id, JSONObject out) {
    reply.send(id, out);
  }
}
