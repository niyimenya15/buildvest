# BuildVest Update Notes

## Business rules updated

- Admin daily allocations now respect a 24-hour earning window.
  - First allocation is allowed only after 24 hours from investment approval/start time.
  - Later allocations are allowed only after 24 hours from the last posted allocation.
  - Duplicate allocations for the same investment/date are still blocked.
- Withdrawal unlocking by five days/five allocations has been removed.
- Minimum withdrawal is now TZS 20,000.
- Pending and approved withdrawals are reserved from the available withdrawable balance until paid or rejected.

## Security improvements

- Stronger password policy: minimum 8 characters, common password blocking, numeric-only password blocking.
- Sensitive POST endpoints now have rate limits: login, register, payments, wallet recharge, investment submission, withdrawals, and chatbot.
- Upload validation added for payment proofs, recharge proofs, equipment images, profile avatars, and feedback screenshots.
- File checks include extension, size, content type, and basic file signature validation.
- Production secret-key guard added so DEBUG=False cannot run with the default development secret.
- Browser/session hardening headers and secure-cookie/HSTS settings added for production.

## UI / content improvements

- Withdrawal pages now show withdrawable balance and minimum payout clearly.
- Admin Daily Allocations page now shows active investments, currently eligible investments, and the minimum withdrawal rule.
- Equipment and help-center text now explains 24-hour posting and TZS 20,000 minimum withdrawal.
- CSS polish added for forms, cards, focus states, hover states, and mobile layout.
- README and in-app help articles updated.

## Verification run

```bash
python manage.py migrate --noinput
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test --verbosity 1
DEBUG=False SECRET_KEY='0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ!@#$%^&*()' ALLOWED_HOSTS='example.com' CSRF_TRUSTED_ORIGINS='https://example.com' python manage.py check --deploy
```

All checks/tests passed in the provided project folder.

## Additional May 15 refinement
- Added M-Pesa as an approved recharge/manual payment method: 0790439494, Rose Robeto Chaula.
- Notifications now support clear-all, per-item delete, and swipe-left delete on the notifications page.
- Top notification dropdown now has a Clear action and delete buttons per item.
- Django flash messages now auto-dismiss faster.
- Public home feedback appears as an auto-rotating slide card; the feedback page uses a story slider.
- Public mobile home top account icon now opens Register and Login links.
- Logged-in Equipment marketplace now uses app-style Starter/Popular/VIP/High Value filter tabs like the mobile home.
