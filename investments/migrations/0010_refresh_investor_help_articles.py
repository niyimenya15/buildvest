from django.db import migrations


def refresh_help_articles(apps, schema_editor):
    HelpArticle = apps.get_model('investments', 'HelpArticle')
    rows = [
        {
            'role': 'public',
            'title': 'What is BuildVest?',
            'slug': 'what-is-buildvest',
            'summary': 'BuildVest helps investors recharge a wallet, buy construction equipment shares, and earn daily allocations.',
            'keywords': 'buildvest, about, project, platform, what is buildvest, equipment investment, wallet, recharge',
            'sort_order': 10,
            'content': (
                'BuildVest is a mobile-first construction equipment investment platform. You recharge your BuildVest wallet, choose equipment shares, buy using your wallet balance, and track daily allocations posted by the BuildVest team. The platform also supports referrals, withdrawals, feedback, notifications, and live customer care.'
            ),
        },
        {
            'role': 'public',
            'title': 'How to create an account',
            'slug': 'how-to-create-account',
            'summary': 'Register using at least two names, phone number, and a password.',
            'keywords': 'register, signup, sign up, create account, phone number, password, account, two names',
            'sort_order': 20,
            'content': (
                'Tap Start Investing, enter at least two official names, your active phone number, and a password of at least 8 characters. Your phone number becomes your login username. If you join from a referral link, BuildVest connects that referral automatically in the background.'
            ),
        },
        {
            'role': 'investor',
            'title': 'How to recharge wallet',
            'slug': 'how-to-recharge-wallet',
            'summary': 'Add money to your BuildVest account before buying shares.',
            'keywords': 'recharge, wallet, add money, deposit, balance, top up, tigo, yas, airtel, proof',
            'sort_order': 30,
            'content': (
                'Open Recharge, enter the amount you want to add, choose Mix by Yas / Tigo Pesa or Airtel Money, follow the payment instructions, then upload a receipt screenshot or paste the transaction message. Admin verifies the proof and credits the amount to your BuildVest wallet.'
            ),
        },
        {
            'role': 'investor',
            'title': 'How to invest',
            'slug': 'how-to-invest',
            'summary': 'Buy equipment shares using your wallet balance.',
            'keywords': 'invest, investment, shares, buy shares, equipment, wallet balance, insufficient balance',
            'sort_order': 40,
            'content': (
                'Open Equipment, choose a machine, select the number of shares, and review the daily, weekly, and monthly return preview. Tap Buy with Wallet to purchase. If your balance is not enough, BuildVest tells you the shortage and asks you to recharge first.'
            ),
        },
        {
            'role': 'investor',
            'title': 'Approved payment numbers',
            'slug': 'manual-payment-instructions',
            'summary': 'Use approved Tanzanian mobile money agents when recharging.',
            'keywords': 'payment, pay, tigo, yas, airtel, agent, number, receipt, transaction message, proof',
            'sort_order': 50,
            'content': (
                'BuildVest currently uses manual mobile money recharge. For Mix by Yas / Tigo Pesa, pay 0714464882 - Paskali Simon Mkalanga. For Airtel Money, pay 0666287157 - Sabrina Abdallah Nzige. After paying, return to the recharge page and submit your proof for verification.'
            ),
        },
        {
            'role': 'investor',
            'title': 'Withdrawals',
            'slug': 'daily-allocations-and-withdrawals',
            'summary': 'Withdraw wallet funds when eligible.',
            'keywords': 'daily allocation, allocation, returns, earnings, withdraw, withdrawal, minimum payout, wallet, balance',
            'sort_order': 60,
            'content': (
                'Daily returns are posted by admin after the investment reaches each 24-hour earning window. Withdrawals are available when the currently withdrawable wallet balance reaches at least TZS 20,000. Pending and approved withdrawal requests are reserved until they are paid or rejected.'
            ),
        },
        {
            'role': 'investor',
            'title': 'Referral rewards',
            'slug': 'referral-rewards',
            'summary': 'Invite friends and earn 10% after verified investments, plus TZS 500,000 after 50 verified referrals.',
            'keywords': 'referral, invite, bonus, 10%, 500000, 500,000, milestone, share link, code',
            'sort_order': 70,
            'content': (
                'Share your referral link with friends and family. When a referred person registers, recharges, buys shares, and the purchase is verified, you earn a 10% referral bonus. When you reach 50 verified referrals, you unlock a TZS 500,000 milestone bonus.'
            ),
        },
    ]
    for row in rows:
        HelpArticle.objects.update_or_create(slug=row['slug'], defaults=row)
    HelpArticle.objects.filter(slug='admin-responsibilities').update(is_active=False)


class Migration(migrations.Migration):
    dependencies = [
        ('investments', '0009_wallet_recharge'),
    ]

    operations = [
        migrations.RunPython(refresh_help_articles, migrations.RunPython.noop),
    ]
