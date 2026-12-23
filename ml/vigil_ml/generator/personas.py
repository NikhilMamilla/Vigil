"""Persona parameters for honest users. All values are synthetic, in INR and IST hours.

Fields (per persona):
  weight            share of users with this persona
  payments_per_day  Poisson mean of honest payments per day (per user it is jittered x lognormal(0, 0.3))
  daily_median_inr  lognormal median of small everyday spend (food, travel, groceries, small supplier bills)
  daily_sigma       lognormal sigma of everyday spend
  bill_median_inr   lognormal median of bills (electricity, phone, fees, restocking)
  bill_sigma        lognormal sigma of bills
  large_median_inr  lognormal median of large payments (rent, deposits, big supplier orders)
  large_sigma       lognormal sigma of large payments
  mix               probability that a payment is (daily, bill, large); sums to 1
  usual_hour        mean local hour of payments (per user it is jittered by N(0, 1.5))
  hour_sd           standard deviation of payment hour around the user's usual hour
  late_night_rate   share of payments made between 00:00 and 05:00 regardless of habit
  pool_size         number of regular payees that repeat payments are drawn from (Zipf-like by rank)
  call_rate         share of payments made while on a phone call
  merchant_share    share of new payees that are shared merchants (rest are individual persons)
  victim_weight     relative chance of being picked as a scam victim
"""

PERSONAS = {
    "salaried": dict(
        weight=0.35,               # largest group of UPI users
        payments_per_day=3.0,      # commute, lunch, groceries
        daily_median_inr=550,      # within the 400 to 800 target
        daily_sigma=0.8,
        bill_median_inr=1800,      # phone, electricity, subscriptions
        bill_sigma=0.6,
        large_median_inr=18000,    # rent and deposits
        large_sigma=0.45,
        mix=(0.80, 0.17, 0.03),
        usual_hour=13.5,           # spread across the working day
        hour_sd=4.0,
        late_night_rate=0.015,     # occasional late food orders
        pool_size=25,
        call_rate=0.08,
        merchant_share=0.55,
        victim_weight=1.0,
    ),
    "student": dict(
        weight=0.25,
        payments_per_day=2.5,      # canteen, travel, splitting bills with friends
        daily_median_inr=200,      # within the 150 to 300 target
        daily_sigma=0.8,
        bill_median_inr=900,       # recharges, books
        bill_sigma=0.6,
        large_median_inr=14000,    # hostel or course fees, PG deposit
        large_sigma=0.40,
        mix=(0.88, 0.10, 0.02),
        usual_hour=15.0,           # later in the day
        hour_sd=4.5,
        late_night_rate=0.025,     # students are up late more often
        pool_size=20,
        call_rate=0.07,
        merchant_share=0.45,
        victim_weight=1.2,         # targeted by fake job and loan offers
    ),
    "shopkeeper": dict(
        weight=0.25,
        payments_per_day=8.0,      # many small supplier payments
        daily_median_inr=1000,     # within the 600 to 1500 target
        daily_sigma=0.7,
        bill_median_inr=3000,      # restocking, shop rent instalments
        bill_sigma=0.6,
        large_median_inr=22000,    # bulk supplier orders
        large_sigma=0.45,
        mix=(0.63, 0.34, 0.03),
        usual_hour=12.0,           # shop hours
        hour_sd=3.5,
        late_night_rate=0.008,
        pool_size=40,              # many suppliers
        call_rate=0.07,            # often confirming orders by phone
        merchant_share=0.35,       # suppliers are mostly individual accounts
        victim_weight=1.0,
    ),
    "senior": dict(
        weight=0.15,
        payments_per_day=1.2,      # few payments
        daily_median_inr=400,      # within the 300 to 600 target
        daily_sigma=0.6,
        bill_median_inr=1500,      # utilities, medicines
        bill_sigma=0.5,
        large_median_inr=12000,    # occasional larger transfers to family
        large_sigma=0.40,
        mix=(0.80, 0.18, 0.02),
        usual_hour=11.0,           # daytime
        hour_sd=2.5,
        late_night_rate=0.003,
        pool_size=12,
        call_rate=0.12,            # often pay while a relative guides them on the phone
        merchant_share=0.40,
        victim_weight=2.0,         # most targeted group
    ),
}
