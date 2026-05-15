from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def seed_help_articles(apps, schema_editor):
    HelpArticle = apps.get_model('investments', 'HelpArticle')
    rows = [
        {
            'role': 'public',
            'title': 'What is BuildVest?',
            'slug': 'what-is-buildvest',
            'summary': 'BuildVest lets users invest in construction equipment and earn admin-posted daily allocations.',
            'keywords': 'buildvest, about, project, platform, what is buildvest, equipment investment',
            'sort_order': 10,
            'content': (
                'BuildVest is a construction equipment investment platform. Users choose equipment such as mixers, trucks, cranes, and excavators, '
                'buy shares, submit manual payment proof, then wait for admin verification. After approval, the investment becomes active and can receive daily allocations posted by admin.'
            ),
        },
        {
            'role': 'public',
            'title': 'How to create an account',
            'slug': 'how-to-create-account',
            'summary': 'Register using three official names, phone number, and password.',
            'keywords': 'register, signup, sign up, create account, phone number, password, account',
            'sort_order': 20,
            'content': (
                'To create an account, tap Start Investing, enter your three official names, phone number, and password. '
                'Your phone number is used as your login username. If you joined through a referral link, the referral is connected automatically in the background.'
            ),
        },
        {
            'role': 'investor',
            'title': 'How to invest',
            'slug': 'how-to-invest',
            'summary': 'Choose equipment, select shares, pick a payment method, and save a pending payment order.',
            'keywords': 'invest, investment, shares, buy shares, equipment, continue to pay, start payment',
            'sort_order': 30,
            'content': (
                'Open Equipment, choose a machine, select the number of shares, and review the dynamic return statement. '
                'Then choose Mix by Yas / Tigo Pesa or Airtel Money and tap Continue to Pay. The system saves a pending payment order so you can leave, pay manually, and return later to upload proof.'
            ),
        },
        {
            'role': 'investor',
            'title': 'Manual payment instructions',
            'slug': 'manual-payment-instructions',
            'summary': 'Payments are offline through approved Tanzanian agents.',
            'keywords': 'payment, pay, tigo, yas, airtel, agent, number, receipt, transaction message, proof',
            'sort_order': 40,
            'content': (
                'BuildVest currently uses manual mobile money payments. For Mix by Yas / Tigo Pesa, pay 0714464882 - Paskali Simon Mkalanga. '
                'For Airtel Money, pay 0666287157 - Sabrina Abdallah Nzige. After paying, return to your pending payment order, upload a receipt screenshot or paste the transaction message, then submit for admin verification.'
            ),
        },
        {
            'role': 'investor',
            'title': 'Pending payments and resume flow',
            'slug': 'pending-payments-resume-flow',
            'summary': 'You can leave the system to pay and resume from the dashboard.',
            'keywords': 'pending payment, resume, continue, upload proof, left system, return, dashboard',
            'sort_order': 50,
            'content': (
                'When you tap Continue to Pay, BuildVest creates a pending payment order. If you leave the app to pay manually, open your dashboard again and find Pending Payments. '
                'Tap Resume Payment to see the same amount, agent details, instructions, and proof upload form.'
            ),
        },
        {
            'role': 'investor',
            'title': 'Daily allocations and withdrawals',
            'slug': 'daily-allocations-and-withdrawals',
            'summary': 'Daily allocations are posted by admin after 24 hours, and withdrawals start from TZS 20,000.',
            'keywords': 'daily allocation, allocation, returns, earnings, withdraw, withdrawal, minimum payout, wallet, balance',
            'sort_order': 60,
            'content': (
                'After admin approves your investment, the first daily return is eligible after 24 hours. Admin posts returns according to each active investment daily income. '
                'You can request a withdrawal when your withdrawable wallet balance reaches at least TZS 20,000.'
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
                'Every investor has a referral link. Share it with friends, family, and colleagues. When a referred person registers, buys shares, and admin verifies the payment, you earn a 10% referral bonus immediately. '
                'When you reach 50 verified referrals, you unlock a TZS 500,000 milestone bonus.'
            ),
        },
        {
            'role': 'admin',
            'title': 'Admin responsibilities',
            'slug': 'admin-responsibilities',
            'summary': 'Admins manage equipment, payments, allocations, withdrawals, referrals, and help articles.',
            'keywords': 'admin, staff, control, equipment, approve, allocations, withdrawals, help articles, chatbot',
            'sort_order': 80,
            'content': (
                'Admins manage the platform from Admin Control and Django Admin. Admins can add or edit equipment, upload equipment images, update price, daily rate, slots, and details, verify payment proofs, post daily allocations, process withdrawals, and update chatbot/help instructions through Help Articles.'
            ),
        },
    ]
    for row in rows:
        HelpArticle.objects.update_or_create(slug=row['slug'], defaults=row)


def unseed_help_articles(apps, schema_editor):
    HelpArticle = apps.get_model('investments', 'HelpArticle')
    HelpArticle.objects.filter(slug__in=[
        'what-is-buildvest',
        'how-to-create-account',
        'how-to-invest',
        'manual-payment-instructions',
        'pending-payments-resume-flow',
        'daily-allocations-and-withdrawals',
        'referral-rewards',
        'admin-responsibilities',
    ]).delete()


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('investments', '0005_equipmentinvestment_order_reference_and_more'),
    ]

    operations = [
        migrations.CreateModel(
            name='HelpArticle',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('role', models.CharField(choices=[('public', 'Public / Guest'), ('investor', 'Investor'), ('admin', 'Admin / Staff')], default='public', max_length=20)),
                ('title', models.CharField(max_length=160)),
                ('slug', models.SlugField(blank=True, max_length=190, unique=True)),
                ('summary', models.CharField(blank=True, max_length=260)),
                ('content', models.TextField(help_text='Customer-care answer or role instruction shown inside the app.')),
                ('keywords', models.CharField(blank=True, help_text='Comma-separated words the chatbot should match.', max_length=260)),
                ('sort_order', models.PositiveIntegerField(default=0)),
                ('is_active', models.BooleanField(default=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'ordering': ['role', 'sort_order', 'title'],
            },
        ),
        migrations.CreateModel(
            name='ChatbotMessage',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('question', models.CharField(max_length=500)),
                ('answer', models.TextField()),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('matched_article', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='chatbot_messages', to='investments.helparticle')),
                ('user', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='chatbot_messages', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['-created_at'],
            },
        ),
        migrations.RunPython(seed_help_articles, unseed_help_articles),
    ]
