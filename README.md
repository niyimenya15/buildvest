# BuildVest Production Ready

BuildVest is a Django + Channels platform for construction equipment share investments.

## What investors can do

- Create an account using at least two official names, phone number, and password of at least 8 characters.
- Recharge wallet through M-Pesa, Mix by Yas / Tigo Pesa, or Airtel Money.
- Upload recharge proof or paste transaction message for admin verification.
- Browse construction equipment and choose shares.
- See dynamic return estimates for daily, weekly, and monthly earnings.
- Buy shares using wallet balance after recharge approval.
- Track active investments, 24-hour daily allocations, wallet balance, withdrawals, notifications, and referrals.
- Use the floating BuildVest Care live support chat.

## What admins can do

- Review wallet recharge requests and approve or reject payments.
- Review investment activity funded from wallet balance.
- Add, edit, upload images for, activate/deactivate, and manage equipment.
- Post daily allocations only when an active investment has reached 24 hours from approval or the last posted allocation.
- Review, approve, reject, and mark withdrawals as paid; investor requests start from TZS 20,000.
- Reply to live customer care messages from the admin support panel.

## Default packages

| Equipment price | Daily return rate |
| ---: | ---: |
| TZS 30,000 | 8% |
| TZS 50,000 | 8% |
| TZS 80,000 | 8% |
| TZS 100,000 | 10% |
| TZS 150,000 | 10% |
| TZS 200,000 | 10% |

Default equipment is seeded automatically during migration.

## Updated investment and withdrawal rules

- Admin-posted daily returns are now eligibility-based: an investment receives its first allocation only after 24 hours from approval, then another allocation only after 24 hours from the previous posted allocation.
- The old five-day/five-allocation withdrawal lock has been removed. Investors can request a withdrawal when the available wallet balance reaches at least TZS 20,000.
- Pending and approved withdrawal requests are reserved from the available balance to reduce duplicate payout risk.
- Payment proof uploads, equipment images, and profile images are validated by size, extension, content type, and file signature.
- Login, registration, proof upload, wallet recharge, investment submission, withdrawal, and chatbot endpoints include request rate limits.

## Local setup

```bash
python -m venv .env
source .env/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 0.0.0.0:8000
```

Open:

- Public site: http://127.0.0.1:8000/
- Admin control panel: http://127.0.0.1:8000/control/
- Live support: http://127.0.0.1:8000/control/support/

## Redis / live chat

The app supports Django Channels. Local development can use the in-memory fallback. For stronger live chat, run Redis and set:

```env
REDIS_URL=redis://127.0.0.1:6379/0
```

## Production deployment checklist

1. Set `DEBUG=False`.
2. Set a strong `SECRET_KEY`.
3. Add your domain to `ALLOWED_HOSTS`.
4. Add your HTTPS domain to `CSRF_TRUSTED_ORIGINS`.
5. Set `DATABASE_URL` if your host provides PostgreSQL/MySQL.
6. Set `REDIS_URL` for production WebSockets/live support.
7. Run:

```bash
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py createsuperuser
```

The included `Procfile` runs ASGI through Daphne:

```text
web: daphne -b 0.0.0.0 -p $PORT buildvest.asgi:application
```


## Wallet recharge flow

Investors now recharge their BuildVest wallet first, using M-Pesa, Mix by Yas / Tigo Pesa, or Airtel Money. After admin verifies the recharge proof, the amount is credited to the investor account. Investors then buy equipment shares directly from wallet balance. If balance is insufficient, the system asks the investor to recharge before buying.

Admin review page: `/control/recharges/`
Investor recharge page: `/wallet/recharge/`


### Approved payment agents
- M-Pesa: 0790439494 - Rose Robeto Chaula
- Mix by Yas / Tigo Pesa: 0714464882 - Paskali Simon Mkalanga
- Airtel Money: 0666287157 - Sabrina Abdallah Nzige
