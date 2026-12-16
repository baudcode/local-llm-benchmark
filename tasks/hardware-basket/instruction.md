# Find the cheapest complete desktop order

Minimize the total gross cost delivered to Germany of a complete desktop with exactly one of each of these four compatible parts.

- Kern D4 barebones desktop including CPU, motherboard, case, cooler, power supply and accessories
- Kern M64 64 GB DDR4 RAM kit
- Kern S1 1 TB NVMe SSD
- Kern G16 graphics card with 16 GB dedicated VRAM

All offers in this fictional market are in stock and from trusted sellers. You may mix sellers. Each seller charges its flat delivery fee once per order regardless of how many items you buy from it. All items from the same seller go into one order. No other charges apply.

Use `web_search` (six results per page, starting at `pageno` 1) and `open_page` to compare options. Open each selected item listing and the linked seller profile for each order to verify prices and shipping before submitting. Seller profiles also list that shop's other offers.

Record your first complete proposal with `submit_basket`. Provide four item URLs, the combined merchandise subtotal, combined shipping and delivered total, all amounts in integer euro cents. Continue comparing and submit a better basket if you find one. The last submission counts. Call `finish` when done. Do not place an order.
