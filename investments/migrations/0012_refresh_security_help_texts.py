from django.db import migrations


def refresh_security_help_texts(apps, schema_editor):
    HelpArticle = apps.get_model('investments', 'HelpArticle')
    HelpArticle.objects.update_or_create(
        slug='how-to-create-account',
        defaults={
            'role': 'public',
            'title': 'How to create an account',
            'summary': 'Register using at least two names, phone number, and a stronger password.',
            'keywords': 'register, signup, sign up, create account, phone number, password, account, two names, security',
            'sort_order': 20,
            'is_active': True,
            'content': (
                'Tap Start Investing, enter at least two official names, your active phone number, and a password of at least 8 characters. '
                'Avoid common or numeric-only passwords. Your phone number becomes your login username. If you join from a referral link, BuildVest connects that referral automatically in the background.'
            ),
        },
    )
    HelpArticle.objects.update_or_create(
        slug='security-and-account-safety',
        defaults={
            'role': 'investor',
            'title': 'Security and account safety',
            'summary': 'Use strong passwords and submit only valid payment/upload files.',
            'keywords': 'security, password, account safety, proof, upload, wallet, withdrawal, hack, hacking',
            'sort_order': 65,
            'is_active': True,
            'content': (
                'Use a password of at least 8 characters and do not share it with anyone. BuildVest limits repeated sensitive requests, validates proof uploads and images, and reserves pending withdrawal amounts to reduce duplicate payout risk. Always confirm payment instructions inside the app before sending money.'
            ),
        },
    )


class Migration(migrations.Migration):
    dependencies = [
        ('investments', '0011_refresh_withdrawal_and_allocation_rules'),
    ]

    operations = [
        migrations.RunPython(refresh_security_help_texts, migrations.RunPython.noop),
    ]
