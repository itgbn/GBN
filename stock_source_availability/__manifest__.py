{
    'name': 'Stock Source Availability',
    'version': '19.0.1.0.0',
    'category': 'Inventory/Inventory',
    'summary': 'Show stock at the source location on transfer lines, color short '
               'lines in red and block validation when the source has no stock',
    'depends': ['stock'],
    'data': [
        'views/stock_picking_views.xml',
    ],
    'license': 'LGPL-3',
    'installable': True,
}
