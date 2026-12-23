# Copyright 2020 VentorTech OU
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

{
    'name': 'Ventor Base',
    'version': '20.0.2.7.0',
    'author': 'VentorTech',
    'website': 'https://ventor.tech/',
    'license': 'LGPL-3',
    'installable': True,
    'images': ['static/description/main_banner.png'],
    'summary': 'Base module that allow relation between Ventor modules',
    'depends': [
        'base',
        'stock',
    ],
    'data': [
        'security/groups.xml',
        'security/ir.access.csv',
        'data/ventor_setting.xml',
        'data/ventor_option_setting.xml',
        'data/ventor_sequence_data.xml',
        'report/report_stockpicking_operations.xml',
        'wizard/allowed_operation_type_wizard_views.xml',
        'views/res_config.xml',
        'views/res_users.xml',
        'views/stock_location.xml',
        'views/stock_picking.xml',
        'views/stock_quant.xml',
        'views/stock_warehouse.xml',
        'views/ventor_option_setting.xml',
        'views/pallet_transfer.xml',
    ],
    'post_init_hook': '_post_init_hook',
    'assets': {
        'web.assets_backend': [
            'ventor_base/static/src/**/*',
        ],
    }
}
