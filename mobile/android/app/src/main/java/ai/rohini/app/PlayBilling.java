package ai.rohini.app;

import android.app.Activity;
import com.android.billingclient.api.BillingClient;
import com.android.billingclient.api.BillingClientStateListener;
import com.android.billingclient.api.BillingFlowParams;
import com.android.billingclient.api.BillingResult;
import com.android.billingclient.api.ConsumeParams;
import com.android.billingclient.api.PendingPurchasesParams;
import com.android.billingclient.api.ProductDetails;
import com.android.billingclient.api.Purchase;
import com.android.billingclient.api.PurchasesUpdatedListener;
import com.android.billingclient.api.QueryProductDetailsParams;
import com.android.billingclient.api.QueryPurchasesParams;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Google Play Billing for the report plans (one-time, consumable products). It is a thin bridge: it lists the products
 * with Google's own price text, opens Google's payment screen, lists purchases that were paid but never finished, and
 * finishes (consumes) a purchase when the page says the server confirmed it. It decides nothing about reports: only the
 * backend adds them, after asking Google.
 *
 * <p>It does nothing until the page asks (the page asks only in a build made with Google Play Billing on), and it
 * never logs a purchase token. Every answer is a small JSON object with a short status word; Google's own error text
 * never reaches the page. All calls must come on the main thread. FLAG_SECURE (MainActivity) is untouched: Google's
 * payment screen is its own window.
 */
final class PlayBilling implements PurchasesUpdatedListener {
  /** Sends one JSON answer back to the page for the request with this id. */
  interface Reply {
    void send(String requestId, JSONObject answer);
  }

  private final Activity activity;
  private final Reply reply;
  private BillingClient client;
  private final Map<String, ProductDetails> details = new HashMap<>();
  /** The id of the page's open "buy" request, answered when Google reports the result of the payment screen. */
  private String pendingBuyId;

  PlayBilling(Activity activity, Reply reply) {
    this.activity = activity;
    this.reply = reply;
  }

  void handle(final String id, String method, String argsJson) {
    final JSONObject args;
    try {
      args = new JSONObject(argsJson == null ? "{}" : argsJson);
    } catch (JSONException e) {
      answer(id, status("error"));
      return;
    }
    switch (method == null ? "" : method) {
      case "products":
        whenReady(id, () -> products(id, args));
        break;
      case "buy":
        whenReady(id, () -> buy(id, args));
        break;
      case "unconsumed":
        whenReady(id, () -> unconsumed(id));
        break;
      case "consume":
        whenReady(id, () -> consume(id, args));
        break;
      default:
        answer(id, status("error"));
    }
  }

  void destroy() {
    if (client != null) client.endConnection();
    client = null;
  }

  // ── connection ──────────────────────────────────────────────────────────────────────────────────
  private void whenReady(final String id, final Runnable work) {
    if (client != null && client.isReady()) {
      work.run();
      return;
    }
    if (client == null) {
      client =
          BillingClient.newBuilder(activity.getApplicationContext())
              .setListener(this)
              .enablePendingPurchases(PendingPurchasesParams.newBuilder().enableOneTimeProducts().build())
              .build();
    }
    client.startConnection(
        new BillingClientStateListener() {
          @Override
          public void onBillingSetupFinished(BillingResult result) {
            if (result.getResponseCode() == BillingClient.BillingResponseCode.OK) {
              work.run();
            } else {
              answer(id, status("unavailable"));
            }
          }

          @Override
          public void onBillingServiceDisconnected() {
            // The next request reconnects.
          }
        });
  }

  // ── requests ────────────────────────────────────────────────────────────────────────────────────
  private void products(final String id, JSONObject args) {
    JSONArray wanted = args.optJSONArray("productIds");
    List<QueryProductDetailsParams.Product> list = new ArrayList<>();
    for (int i = 0; wanted != null && i < wanted.length(); i++) {
      String productId = wanted.optString(i, "");
      if (productId.isEmpty()) continue;
      list.add(
          QueryProductDetailsParams.Product.newBuilder()
              .setProductId(productId)
              .setProductType(BillingClient.ProductType.INAPP)
              .build());
    }
    if (list.isEmpty()) {
      answer(id, productsAnswer(new ArrayList<>()));
      return;
    }
    client.queryProductDetailsAsync(
        QueryProductDetailsParams.newBuilder().setProductList(list).build(),
        (result, queried) -> {
          List<ProductDetails> found =
              result.getResponseCode() == BillingClient.BillingResponseCode.OK
                  ? queried.getProductDetailsList()
                  : new ArrayList<>();
          for (ProductDetails d : found) details.put(d.getProductId(), d);
          answer(id, productsAnswer(found));
        });
  }

  private JSONObject productsAnswer(List<ProductDetails> found) {
    JSONArray rows = new JSONArray();
    try {
      for (ProductDetails d : found) {
        ProductDetails.OneTimePurchaseOfferDetails offer = d.getOneTimePurchaseOfferDetails();
        if (offer == null) continue;
        // The price text is exactly what Google Play shows this person; the app never writes a price.
        rows.put(new JSONObject().put("productId", d.getProductId()).put("price", offer.getFormattedPrice()));
      }
      return new JSONObject().put("products", rows);
    } catch (JSONException e) {
      return status("error");
    }
  }

  private void buy(final String id, JSONObject args) {
    String productId = args.optString("productId", "");
    String accountId = args.optString("accountId", "");
    ProductDetails product = details.get(productId);
    if (product == null || accountId.isEmpty() || accountId.length() > 64) {
      answer(id, status("unavailable"));
      return;
    }
    if (pendingBuyId != null) { // one payment screen at a time
      answer(id, status("error"));
      return;
    }
    BillingFlowParams params =
        BillingFlowParams.newBuilder()
            .setProductDetailsParamsList(
                Collections.singletonList(
                    BillingFlowParams.ProductDetailsParams.newBuilder().setProductDetails(product).build()))
            // The server compares this with a hash of the signed-in user id, so a purchase belongs to one account.
            .setObfuscatedAccountId(accountId)
            .build();
    pendingBuyId = id;
    BillingResult started = client.launchBillingFlow(activity, params);
    if (started.getResponseCode() != BillingClient.BillingResponseCode.OK) {
      pendingBuyId = null;
      answer(id, status(wordFor(started.getResponseCode())));
    }
  }

  /** Google's answer from its payment screen. */
  @Override
  public void onPurchasesUpdated(BillingResult result, List<Purchase> purchases) {
    final String id = pendingBuyId;
    pendingBuyId = null;
    if (id == null) return; // a purchase finishing later (pending -> paid) is picked up by "unconsumed" at the next start
    int code = result.getResponseCode();
    if (code == BillingClient.BillingResponseCode.OK && purchases != null) {
      for (Purchase p : purchases) {
        if (p.getProducts().isEmpty()) continue;
        if (p.getPurchaseState() == Purchase.PurchaseState.PURCHASED) {
          try {
            answer(id, status("purchased").put("productId", p.getProducts().get(0)).put("token", p.getPurchaseToken()));
          } catch (JSONException e) {
            answer(id, status("error"));
          }
          return;
        }
        if (p.getPurchaseState() == Purchase.PurchaseState.PENDING) {
          answer(id, status("pending"));
          return;
        }
      }
      answer(id, status("error"));
      return;
    }
    answer(id, status(wordFor(code)));
  }

  private void unconsumed(final String id) {
    client.queryPurchasesAsync(
        QueryPurchasesParams.newBuilder().setProductType(BillingClient.ProductType.INAPP).build(),
        (result, purchases) -> {
          JSONArray rows = new JSONArray();
          if (result.getResponseCode() == BillingClient.BillingResponseCode.OK) {
            for (Purchase p : purchases) {
              if (p.getPurchaseState() != Purchase.PurchaseState.PURCHASED || p.getProducts().isEmpty()) continue;
              try {
                rows.put(new JSONObject().put("productId", p.getProducts().get(0)).put("token", p.getPurchaseToken()));
              } catch (JSONException ignored) {
                // skip a row that cannot be written
              }
            }
          }
          try {
            answer(id, new JSONObject().put("purchases", rows));
          } catch (JSONException e) {
            answer(id, status("error"));
          }
        });
  }

  private void consume(final String id, JSONObject args) {
    String token = args.optString("token", "");
    if (token.isEmpty()) {
      answer(id, status("error"));
      return;
    }
    client.consumeAsync(
        ConsumeParams.newBuilder().setPurchaseToken(token).build(),
        (result, consumedToken) -> {
          int code = result.getResponseCode();
          // "not owned" means it was already consumed: also done.
          boolean done =
              code == BillingClient.BillingResponseCode.OK || code == BillingClient.BillingResponseCode.ITEM_NOT_OWNED;
          try {
            answer(id, new JSONObject().put("ok", done));
          } catch (JSONException e) {
            answer(id, status("error"));
          }
        });
  }

  // ── helpers ─────────────────────────────────────────────────────────────────────────────────────
  private static String wordFor(int code) {
    switch (code) {
      case BillingClient.BillingResponseCode.USER_CANCELED:
        return "cancelled";
      case BillingClient.BillingResponseCode.ITEM_ALREADY_OWNED:
        return "already_owned";
      case BillingClient.BillingResponseCode.BILLING_UNAVAILABLE:
      case BillingClient.BillingResponseCode.FEATURE_NOT_SUPPORTED:
      case BillingClient.BillingResponseCode.ITEM_UNAVAILABLE:
      case BillingClient.BillingResponseCode.SERVICE_UNAVAILABLE:
      case BillingClient.BillingResponseCode.SERVICE_DISCONNECTED:
        return "unavailable";
      default:
        return "error";
    }
  }

  private static JSONObject status(String word) {
    try {
      return new JSONObject().put("status", word);
    } catch (JSONException e) {
      return new JSONObject();
    }
  }

  private void answer(String id, JSONObject json) {
    reply.send(id, json);
  }
}
