"""
Shopify Order Inspection & Manual Fulfillment Script (Phong Thuy Phuc An - phongthuynova.com)
Supports:
  python C:/Users/Admin/Desktop/Nova\\scripts\\shopify_order_fulfill.py list
  python C:/Users/Admin/Desktop/Nova\\scripts\\shopify_order_fulfill.py fulfill --order-id <ORDER_ID> --tracking-number <TRACKING> --carrier <CARRIER> [--notify]
"""
import argparse
import json
import subprocess
from pathlib import Path

CONFIG_PATH = Path(r"C:/Users/Admin/Desktop/Nova\data\shopify_store_config.json")


def get_fresh_token() -> tuple[str, str]:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    shop = cfg["shop_domain"]
    cid = cfg["client_id"]
    cs = cfg["client_secret"]
    r = subprocess.run(
        [
            "curl.exe", "-s", "-X", "POST",
            f"https://{shop}/admin/oauth/access_token",
            "-H", "Content-Type: application/x-www-form-urlencoded",
            "-d", f"grant_type=client_credentials&client_id={cid}&client_secret={cs}"
        ],
        capture_output=True, text=True, encoding="utf-8"
    )
    data = json.loads(r.stdout)
    if "access_token" in data:
        cfg["access_token"] = data["access_token"]
        cfg["scopes"] = data.get("scope", cfg.get("scopes", ""))
        CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    return shop, cfg["access_token"]


def graphql_req(shop: str, token: str, query: str, variables: dict = None) -> dict:
    tmp = Path(r"C:/Users/Admin/Desktop/Nova\data\_tmp_shopify_gq.json")
    payload = {"query": query}
    if variables:
        payload["variables"] = variables
    tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run(
        [
            "curl.exe", "-g", "-s", "-X", "POST",
            f"https://{shop}/admin/api/2025-01/graphql.json",
            "-H", f"X-Shopify-Access-Token: {token}",
            "-H", "Content-Type: application/json",
            "-d", f"@{tmp}"
        ],
        capture_output=True, text=True, encoding="utf-8"
    )
    return json.loads(r.stdout)


def list_orders():
    shop, token = get_fresh_token()
    r = subprocess.run(
        [
            "curl.exe", "-s",
            f"https://{shop}/admin/api/2025-01/orders.json?status=any&limit=20",
            "-H", f"X-Shopify-Access-Token: {token}"
        ],
        capture_output=True, text=True, encoding="utf-8"
    )
    data = json.loads(r.stdout)
    orders = data.get("orders", [])
    print(f"Total orders found: {len(orders)}")
    for o in orders:
        addr = o.get("shipping_address") or {}
        items = ", ".join([f"{li['quantity']}x {li['title']}" for li in o.get("line_items", [])])
        print(
            f"- Order {o['name']} (ID: {o['id']}) | Financial: {o['financial_status']} | "
            f"Fulfillment: {o['fulfillment_status'] or 'unfulfilled'} | Total: ${o['total_price']} {o['currency']} | "
            f"Customer: {addr.get('name')} ({addr.get('phone')}) - {addr.get('address1')}, {addr.get('city')}, {addr.get('province_code')} {addr.get('zip')}, {addr.get('country')} | "
            f"Items: {items}"
        )


def fulfill_order(order_id: str, tracking_number: str, carrier: str, notify: bool = True):
    shop, token = get_fresh_token()
    gid = order_id if order_id.startswith("gid://") else f"gid://shopify/Order/{order_id}"
    q_fo = """
    query($id: ID!) {
      order(id: $id) {
        id
        name
        fulfillmentOrders(first: 5) {
          nodes {
            id
            status
            lineItems(first: 20) {
              nodes {
                id
                remainingQuantity
              }
            }
          }
        }
      }
    }
    """
    fo_res = graphql_req(shop, token, q_fo, {"id": gid})
    fo_nodes = fo_res.get("data", {}).get("order", {}).get("fulfillmentOrders", {}).get("nodes", [])
    open_fos = [fo for fo in fo_nodes if fo["status"] in ("OPEN", "IN_PROGRESS")]
    if not open_fos:
        print("No open fulfillmentOrders found:", json.dumps(fo_res, indent=2, ensure_ascii=False))
        return

    line_items_by_fo = []
    for fo in open_fos:
        fo_lines = [
            {"id": li["id"], "quantity": li["remainingQuantity"]}
            for li in fo["lineItems"]["nodes"]
            if li["remainingQuantity"] > 0
        ]
        if fo_lines:
            line_items_by_fo.append({
                "fulfillmentOrderId": fo["id"],
                "fulfillmentOrderLineItems": fo_lines
            })

    mut = """
    mutation fulfillmentCreate($fulfillment: FulfillmentInput!) {
      fulfillmentCreate(fulfillment: $fulfillment) {
        fulfillment {
          id
          status
          trackingInfo(first: 5) {
            company
            number
            url
          }
        }
        userErrors {
          field
          message
        }
      }
    }
    """
    vars_payload = {
        "fulfillment": {
            "lineItemsByFulfillmentOrder": line_items_by_fo,
            "notifyCustomer": notify,
            "trackingInfo": {
                "company": carrier,
                "number": tracking_number
            }
        }
    }
    res = graphql_req(shop, token, mut, vars_payload)
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    p_f = sub.add_parser("fulfill")
    p_f.add_argument("--order-id", required=True)
    p_f.add_argument("--tracking-number", required=True)
    p_f.add_argument("--carrier", default="DHL Express")
    p_f.add_argument("--notify", action="store_true", default=True)
    args = parser.parse_args()
    if args.cmd == "list":
        list_orders()
    elif args.cmd == "fulfill":
        fulfill_order(args.order_id, args.tracking_number, args.carrier, args.notify)
