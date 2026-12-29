NIMBUS INTERNAL GUIDE
Nimbus Library is a fictional community library in the town of Bellwick.
The library opens Tuesday through Saturday, from 09:00 to 17:00.
Members may borrow up to four books for 14 days.
Late returns cost £0.25 per book per day, capped at £5 per book.
हिंदी: रविवार और सोमवार को पुस्तकालय बंद रहता है।
Español: Los estudiantes reciben una membresía gratuita.
The Python function below calculates the late fee for one book.
A negative number of overdue days is treated as zero.
NIMBUS INTERNAL GUIDE
,,,,...




asasa




a
```python
def late_fee(days_overdue):
    daily_rate = 0.25
    maximum_fee = 5.00
    chargeable_days = max(0, days_overdue)
    return min(chargeable_days * daily_rate, maximum_fee)
```
