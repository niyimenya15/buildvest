from django.db import migrations


def refresh_rules(apps, schema_editor):
    HelpArticle = apps.get_model('investments', 'HelpArticle')
    HelpArticle.objects.update_or_create(
        slug='daily-allocations-and-withdrawals',
        defaults={
            'role': 'investor',
            'title': 'Daily returns and withdrawals',
            'summary': 'Daily returns are posted after 24 hours, and withdrawals start from TZS 20,000.',
            'keywords': 'daily allocation, allocation, returns, earnings, withdraw, withdrawal, 24 hours, minimum 20000, wallet, balance',
            'sort_order': 60,
            'is_active': True,
            'content': (
                'After admin approves your investment, the first daily return becomes eligible after 24 hours. '
                'Admin then posts eligible daily allocations to your wallet according to each investment daily return amount. '
                'Withdrawal is no longer locked by the old multi-day allocation rule; the minimum withdrawal request is TZS 20,000, while pending/approved requests are reserved to prevent duplicate withdrawals.'
            ),
        },
    )
    HelpArticle.objects.update_or_create(
        slug='admin-daily-allocation-rules',
        defaults={
            'role': 'admin',
            'title': 'Admin daily allocation rules',
            'summary': 'Post only eligible 24-hour returns and process withdrawals from TZS 20,000.',
            'keywords': 'admin, staff, daily allocation, post returns, 24 hours, withdrawal, minimum 20000',
            'sort_order': 65,
            'is_active': True,
            'content': (
                'Use Admin Control > Daily Allocations to post eligible returns. The system skips investments that have not reached 24 hours since approval or the previous return, and prevents duplicate allocations for the same investment/date. '
                'Withdrawals can be requested from TZS 20,000 upward and should be approved, paid, or rejected from the withdrawals panel.'
            ),
        },
    )


class Migration(migrations.Migration):
    dependencies = [
        ('investments', '0010_refresh_investor_help_articles'),
    ]

    operations = [
        migrations.RunPython(refresh_rules, migrations.RunPython.noop),
    ]
