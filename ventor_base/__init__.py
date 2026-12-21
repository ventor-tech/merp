# Copyright 2020 VentorTech OU
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

from . import models
from . import report
from . import wizard
from .models.ir_access import APP_GRANT_NAMES

def _enable_stock_picking_batch(env):
    # Ventor Base included Batch Picking as a dependency before Odoo 20.
    env.ref('base.group_user')._apply_group(env.ref('stock.group_stock_picking_batch'))


def _replace_app_metadata_grants(env):
    """Give the metadata read to regular users through Ventor's rows only.

    The released Ventor apps create their own rows (APP_GRANT_NAMES) for base.group_user,
    and the app from LIGHT-015 on for base.group_user_regular. Where such a row is active,
    Ventor's row takes over and the app's rows are deactivated, so Light users lose the read.
    """
    group_user = env.ref('base.group_user')
    group_regular = env.ref('base.group_user_regular')
    for xmlid in ('ventor_base.access_ventor_model_fields', 'ventor_base.access_ventor_model_data'):
        grant = env.ref(xmlid, raise_if_not_found=False)
        if not grant:
            continue
        if grant.group_id == group_user:
            grant.group_id = group_regular
        app_grants = env['ir.access'].search([
            ('model_id', '=', grant.model_id.id),
            ('group_id', 'in', (group_user | group_regular).ids),
            ('name', 'in', APP_GRANT_NAMES),
        ]).filtered(lambda row: not row.get_external_id()[row.id])
        if app_grants:
            grant.active = True
            app_grants.active = False


def _post_init_hook(env):
    """
    This hook updates Ventor Settings in Operation Types
    And adds regular users and administrators to Ventor - Administrator Role
    """
    _enable_stock_picking_batch(env)

    users_model = env['res.users']

    # Odoo 20: any Ventor group turns a Light user into a regular, paid user.
    values = [(4, user.id) for user in users_model.search([('role', 'in', ('regular_user', 'group_system'))])]
    env.ref('ventor_base.ventor_role_admin').user_ids = values

    _replace_app_metadata_grants(env)

    env.cr.execute(
        """
        UPDATE stock_picking_type
        SET
            change_destination_location = True,
            show_next_product = CASE code when 'incoming' THEN False ELSE True END
        """
    )

    users = users_model.with_context(active_test=False).search(
        [
            ('allowed_warehouse_ids', '=', False),
            ('share', '=', False)
        ]
    )
    warehouses = env['stock.warehouse'].with_context(active_test=False).search([])
    picking_types = env['stock.picking.type'].with_context(active_test=False).search([
        ('warehouse_id', 'in', warehouses.ids)
    ])
    for user in users:
        user.allowed_warehouse_ids = [(6, 0, warehouses.ids)]
        user.allowed_operation_type_ids = [(6, 0, picking_types.ids)]

    group_settings = env['res.config.settings'].default_get(
        [
            'group_stock_tracking_lot',
            'group_stock_tracking_owner',
        ]
    )

    # Enable Ventor settings related on Packages
    if group_settings.get('group_stock_tracking_lot'):
        ventor_packages_settings = env['ventor.option.setting'].search(
            [
                ('technical_name', '=', 'manage_packages'),
            ]
        )
        ventor_packages_settings.value = env.ref('ventor_base.bool_true')

    # Enable Ventor settings related on Consignment
    if group_settings.get('group_stock_tracking_owner'):
        ventor_owner_settings = env['ventor.option.setting'].search(
            [
                ('technical_name', '=', 'manage_product_owner'),
            ]
        )
        ventor_owner_settings.value = env.ref('ventor_base.bool_true')

    # Enable Ventor settings related on Quality Control module
    is_qc_installed = env.user.is_module_installed('quality_control')
    if is_qc_installed:
        # BP, CP, WP menus
        ventor_quality_control_settings = env['ventor.option.setting'].search(
            [
                ('technical_name', '=', 'quality_check_per_product_line'),
            ]
        )
        ventor_quality_control_settings.value = env.ref('ventor_base.bool_true')
        # WO operation types:
        stock_picking_type_ids = env['stock.picking.type'].with_context(active_test=False).search([])
        stock_picking_type_ids.quality_check_per_product_line = True
