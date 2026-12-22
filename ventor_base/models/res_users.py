# Copyright 2020 VentorTech OU
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

import json
from collections import defaultdict

from odoo import Command, _, api, fields, models


class ResUsers(models.Model):
    _inherit = 'res.users'

    allowed_warehouse_ids = fields.Many2many(
        comodel_name='stock.warehouse',
        string='Allowed Warehouses',
        help='List of all warehouses user has access to',
    )

    allowed_operation_type_ids = fields.Many2many(
        comodel_name='stock.picking.type',
        string='Allowed Operation Types',
        readonly=True,
        help='List of all operation types user has access to',
    )

    custom_package_name = fields.Char(
        string='Custom Build Name',
        compute="_compute_custom_package_name",
        compute_sudo=True,
    )

    ventor_base_version = fields.Char(
        compute="_compute_ventor_base_version",
        compute_sudo=True,
        readonly=True,
    )

    ventor_global_settings = fields.Text(
        string='Global Settings',
        readonly=True,
        compute='_compute_global_settings'
    )

    ventor_user_settings = fields.Text(
        string='User Settings',
        user_writeable=True,
    )

    ventor_filter_settings = fields.Text(
        string='Filter Settings',
        user_writeable=True,
    )

    def action_configure_allowed_operation_types(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Allowed Operation Types'),
            'res_model': 'res.users.allowed.operation.type.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_user_id': self.id,
            },
        }

    def _compute_custom_package_name(self):
        custom_package_name = (
            self.env["ir.config_parameter"]
            .get_str("ventor_base.custom_package_name")
        )
        self.custom_package_name = custom_package_name

    def _compute_ventor_base_version(self):
        ventor_base_version = (
            self.env["ir.module.module"]
            .search([("name", "=", "ventor_base"), ("state", "=", "installed")])
            .latest_version
        )
        for user in self:
            if ventor_base_version:
                user.ventor_base_version = ventor_base_version
            else:
                user.ventor_base_version = ""

    @api.depends('allowed_warehouse_ids', 'allowed_operation_type_ids', 'all_group_ids')
    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_global_settings(self):
        settings = []
        operation_types = self.env['stock.picking.type']
        if operation_types.has_access('read'):
            operation_types = operation_types.search([('active', '=', True)])
        for stock_picking_type in operation_types:
            stock_picking_type_settings = stock_picking_type.get_warehouse_operation_settings()
            if stock_picking_type.code != 'outgoing':
                stock_picking_type_settings['settings'].pop('check_shipping_information')
            if stock_picking_type.code != 'incoming':
                stock_picking_type_settings['settings'].pop('hide_qty_to_receive')
            settings.append(stock_picking_type_settings)

        ventor_option_settings = self.env['ventor.option.setting'].sudo().get_general_settings()
        ventor_option_settings['operation_types'] = settings
        with_wave = json.dumps(ventor_option_settings, indent='    ', sort_keys=True)
        ventor_option_settings.pop('wave_picking', None)
        without_wave = json.dumps(ventor_option_settings, indent='    ', sort_keys=True)
        wave_group = self.env.ref('ventor_base.merp_wave_picking_menu')
        for user in self:
            user.ventor_global_settings = with_wave if wave_group in user.all_group_ids else without_wave

    def _set_operation_types(self, previous_wh_ids_by_user):
        changes = {}
        changed_warehouse_ids = set()
        for user in self.with_context(active_test=False):
            previous_wh_ids = previous_wh_ids_by_user[user.id]
            current_wh_ids = set(user.allowed_warehouse_ids.ids)
            added_wh_ids = current_wh_ids - previous_wh_ids
            removed_wh_ids = previous_wh_ids - current_wh_ids
            if added_wh_ids or removed_wh_ids:
                changes[user.id] = (added_wh_ids, removed_wh_ids)
                changed_warehouse_ids.update(added_wh_ids | removed_wh_ids)

        if not changes:
            return

        operation_types = self.env['stock.picking.type'].with_context(active_test=False).search([
            ('warehouse_id', 'in', list(changed_warehouse_ids)),
        ])
        types_by_warehouse = {
            warehouse.id: picking_types
            for warehouse, picking_types in operation_types.grouped('warehouse_id').items()
        }
        users_by_commands = defaultdict(list)
        for user_id, (added_wh_ids, removed_wh_ids) in changes.items():
            commands = [
                Command.link(operation_type.id)
                for warehouse_id in sorted(added_wh_ids)
                for operation_type in types_by_warehouse.get(warehouse_id, ())
                if operation_type.active
            ] + [
                Command.unlink(operation_type.id)
                for warehouse_id in sorted(removed_wh_ids)
                for operation_type in types_by_warehouse.get(warehouse_id, ())
            ]
            if commands:
                users_by_commands[tuple(commands)].append(user_id)

        for commands, user_ids in users_by_commands.items():
            self.browse(user_ids).allowed_operation_type_ids = list(commands)

    @api.model_create_multi
    def create(self, vals_list):
        users = super().create(vals_list)
        # write() fills Allowed Operation Types from the warehouses, create() has to do it too.
        users_to_fill = users.filtered(lambda user: user.allowed_warehouse_ids and not user.allowed_operation_type_ids)
        users_to_fill._set_operation_types({user.id: set() for user in users_to_fill})
        if not users.allowed_warehouse_ids:
            warehouses = self.env['stock.warehouse'].sudo().with_context(active_test=False).search([
                ('company_id', 'in', users.company_ids.ids),
            ])
            users.allowed_warehouse_ids = [Command.set(warehouses.ids)]
        return users

    def write(self, vals):
        if (
            vals
            and not self.env.su
            and self == self.env.user
            and set(vals) <= {'ventor_user_settings', 'ventor_filter_settings'}
            and self.env.user.has_group('base.group_portal')
        ):
            # Odoo 19 allowed portal users to save their own Ventor preferences.
            return super(ResUsers, self.sudo()).write(vals)

        warehouses_changed = 'allowed_warehouse_ids' in vals
        operation_types_changed = 'allowed_operation_type_ids' in vals

        if not (warehouses_changed or operation_types_changed):
            return super().write(vals)

        previous_wh_ids_by_user = {}
        if warehouses_changed:
            previous_wh_ids_by_user = {
                user.id: set(user.allowed_warehouse_ids.ids)
                for user in self.with_context(active_test=False)
            }

        result = super().write(vals)
        if result:
            self.env.transaction.invalidate_access_cache()
            self.env.transaction.invalidate_ormcache()

            if warehouses_changed:
                self._set_operation_types(previous_wh_ids_by_user)

        return result
