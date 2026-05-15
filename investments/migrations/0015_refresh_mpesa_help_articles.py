from django.db import migrations


def refresh_mpesa_help_articles(apps, schema_editor):
    HelpArticle = apps.get_model('investments', 'HelpArticle')
    HelpArticle.objects.update_or_create(
        slug='how-to-recharge-wallet',
        defaults={
            'role': 'investor',
            'title': 'How to recharge wallet',
            'summary': 'Add money to your BuildVest account before buying shares.',
            'keywords': 'recharge, wallet, add money, deposit, balance, top up, mpesa, m-pesa, tigo, yas, airtel, proof',
            'sort_order': 30,
            'is_active': True,
            'content': (
                'Open Recharge, enter the amount you want to add, choose M-Pesa, Mix by Yas / Tigo Pesa, or Airtel Money, follow the payment instructions, then upload a receipt screenshot or paste the transaction message. Admin verifies the proof and credits the amount to your BuildVest wallet.'
            ),
        },
    )
    HelpArticle.objects.update_or_create(
        slug='manual-payment-instructions',
        defaults={
            'role': 'investor',
            'title': 'Approved payment numbers',
            'summary': 'Use approved Tanzanian mobile money agents when recharging.',
            'keywords': 'payment, pay, mpesa, m-pesa, tigo, yas, airtel, agent, number, receipt, transaction message, proof',
            'sort_order': 50,
            'is_active': True,
            'content': (
                'BuildVest currently uses manual mobile money recharge. For M-Pesa, pay 0790439494 - Rose Robeto Chaula. For Mix by Yas / Tigo Pesa, pay 0714464882 - Paskali Simon Mkalanga. For Airtel Money, pay 0666287157 - Sabrina Abdallah Nzige. After paying, return to the recharge page and submit your proof for verification.'
            ),
        },
    )


class Migration(migrations.Migration):
    dependencies = [
        ('investments', '0014_alter_equipmentinvestment_payment_method_and_more'),
    ]

    operations = [
        migrations.RunPython(refresh_mpesa_help_articles, migrations.RunPython.noop),
    ]
