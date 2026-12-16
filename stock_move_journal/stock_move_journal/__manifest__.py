{
    'name': 'Stock Move Journal Entries',
    'version': '19.0.1.0.0',
    'category': 'Accounting',
    'summary': 'Post a journal entry for every validated stock transfer (Odoo 16 style)',
    'depends': ['stock_account'],
    'data': [
        'views/product_category_views.xml',
    ],
    'license': 'LGPL-3',
    'installable': True,
}
