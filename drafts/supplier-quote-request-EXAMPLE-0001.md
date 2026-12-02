# Supplier quote request: 30 units of the example item (DRAFT, NOT SENT)

SYNTHETIC EXAMPLE - not a real deal. It shows the shape of a Mode 3 supplier request.

Status: DRAFT until seat 8 records a PASS for this exact version and the owner approves the exact wording and the recipients.

Rule (Mode 3): this text goes to suppliers. It must never name the buyer, the buyer's street address, the notice id or any government email. ZIP code only. Run `python -I review/leak_check.py` before the owner approves anything here.

If a supplier asks who the customer is, the owner says: "I quote for a customer. I cannot share the name." Nothing untrue is ever said.

Ask every supplier for: unit price, volume price, stock and lead time, delivered price to the ZIP code, country of origin, net 30 terms, part number, sell unit and pack size, ship and arrival dates, papers (test report or certificate), and whether the quantity can be HELD, for how long and on what terms. Record price, stock and hold as three separate facts: PUBLISHED, VERBAL, WRITTEN_OFFER, CONFIRMED_HOLD, PO_ACKNOWLEDGED. Only a written, dated quote counts.

## Short call script

```short-script
Hello. My name is {{OWNER_NAME}}. I am a small business in Houston.
I need a quote for thirty units of model E X one hundred.
Please tell me:
1. The grade.
2. The price for each unit, and the price for thirty.
3. The delivered price to ZIP code zero zero zero zero zero.
4. How long the price is good.
5. Where it was made.
6. Do you give net thirty days?
7. If my order comes in two weeks, will you hold thirty units for me? On what terms?
Can you send the quote by email? Thank you.
```

## Full call script

```full-script
Hello. My name is {{OWNER_NAME}}. I am a small business in Houston. I need a quote.

ITEM
Thirty units of model E X one hundred. New.
Do you have it in stock? Which grade do you have?
Is it uncoated, or does it have a factory coating?
What is the exact part number? Do you sell single units or a pack?

PRICE
What is the price for each unit? What is the total for thirty? Is there a lower price for thirty?

DELIVERY
What is the delivered price to ZIP code zero zero zero zero zero?
Do you need a liftgate or a dock? What day will it ship, and what day will it arrive?

HOLDING THE STOCK
If my order comes in two weeks, is the quantity held for me? For how long? Is there a cost?

HOW LONG THE PRICE IS GOOD
Can you hold this price until April fifteenth, twenty twenty-seven? If not, what date?

PAYMENT
Do you give net thirty days to a new business? If not, what do you need before you ship?

ORIGIN AND PAPERS
Where was it made? Do you give a test report or a certificate of conformance?

CLOSE
Please send the written quote by email with the date, your name, the part number and the terms. Thank you.

IF HE OR SHE ASKS WHO THE CUSTOMER IS
Say: "I quote for a customer. I cannot share the name."
```

## Written request (email)

```email
To: supplier-a@example.com
Subject: Quote request: 30 units model EX-100, delivered to ZIP 00000

Hello,

I am a small business in Houston. Please send me a written quote for:

Item: model EX-100, new
Quantity: 30 units
Delivery: delivered price to ZIP code 00000 (please show freight and any liftgate or dock charge)

Please include:
1. Grade, and whether there is a factory coating
2. Part number, and how it is sold (single units or a pack)
3. Price for each unit, price for 30, and any lower price for 30
4. In stock now? If not, the lead time. Please give the ship date and the arrival date
5. How long the price is good (I need it until April 15, 2027, or tell me your date)
6. Country of origin, and whether you give a test report or a certificate of conformance
7. Payment terms: do you give net 30 to a new business?
8. What happens if units arrive damaged
9. If my order comes in about two weeks, will you hold the 30 units for me? For how long, on what terms, and at what cost?

Thank you,
{{OWNER_NAME}}
{{COMPANY_NAME}}
Houston, Texas
```
