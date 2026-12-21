# Copyright 2020 VentorTech OU
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

from odoo import _, models, fields, api
from odoo.exceptions import UserError
from odoo.modules.module import get_manifest
import logging

_logger = logging.getLogger(__name__)


class VentorConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    logotype_file = fields.Binary(
        string='Ventor Application Logo File',
        related='company_id.logotype_file',
        readonly=False
    )

    module_outgoing_routing = fields.Boolean(
        string='Outgoing Routing'
    )

    add_barcode_on_view = fields.Boolean(
        string='Show the Location barcode field on the form',
    )

    base_version = fields.Char(
        string='Base Module Version',
        compute='_compute_base_version',
        store=False,
    )

    barcode_on_picking_document = fields.Boolean(
        string='Show Sales Order Barcode on Picking document',
        readonly=False,
        related='company_id.barcode_on_picking_document',
    )

    force_lot_validation_on_inventory_adjustment = fields.Boolean(
        string='Force Lot Validation on Inventory Adjustment',
        readonly=False,
        related='company_id.force_lot_validation_on_inventory_adjustment',
    )

    custom_package_name = fields.Char(
        string='Custom package name',
        config_parameter='ventor_base.custom_package_name',
    )

    ventor_access_status = fields.Char(
        string='Ventor Access Status',
        compute='_compute_ventor_access_status',
        compute_sudo=True,
    )

    @api.onchange('module_outgoing_routing')
    def _onchange_module_outgoing_routing(self):
        warning = self._get_outgoing_routing_warning()
        if warning:
            self.module_outgoing_routing = False
            return {
                'warning': {
                    'title': _("Warning"),
                    'message': warning,
                }
            }

    def _get_outgoing_routing_warning(self):
        if not self.module_outgoing_routing:
            return False
        manifest = get_manifest('outgoing_routing')
        if not manifest:
            return _("The module cannot be installed. "
                     "To install the Outgoing Routing module, please add it to your server.\n\n"
                     "Our repository: https://github.com/ventor-tech/merp")
        if not manifest.get('installable'):
            return _("The module cannot be installed. "
                     "Please add a version of Outgoing Routing compatible with this Odoo server.")
        return False

    @api.depends('company_id')
    def _compute_base_version(self):
        self.env.cr.execute(
            "SELECT latest_version FROM ir_module_module WHERE name='ventor_base'"
        )
        result = self.env.cr.fetchone()
        full_version = result and result[0]
        split_value = full_version and full_version.split('.')
        self.base_version = split_value and '.'.join(split_value[-3:])

    @api.depends('company_id')
    def _compute_ventor_access_status(self):
        grants = self._get_ventor_metadata_grants()
        if len(grants) == 2 and all(grants.mapped('active')):
            self.ventor_access_status = 'Access is provided'
        else:
            self.ventor_access_status = 'Access is not provided'

    def add_ventor_access(self):
        self.ensure_one()
        self.check_access('write')
        grants = self.sudo()._get_ventor_metadata_grants()
        if len(grants) != 2:
            raise UserError(self.env._("The Ventor metadata access rules must grant only read access to regular users."))
        grants.filtered(lambda grant: not grant.active).active = True
        self.invalidate_recordset(['ventor_access_status'])

    @api.model
    def _get_ventor_metadata_grants(self):
        grants = self.env['ir.access']
        group = self.env.ref('base.group_user_regular')
        for grant_xmlid, model_xmlid in (
            ('ventor_base.access_ventor_model_fields', 'base.model_ir_model_fields'),
            ('ventor_base.access_ventor_model_data', 'base.model_ir_model_data'),
        ):
            grant = self.env.ref(grant_xmlid, raise_if_not_found=False)
            if (
                grant
                and grant.model_id == self.env.ref(model_xmlid)
                and grant.group_id == group
                and grant.operation == 'r'
                and grant.domain in (False, '[]')
            ):
                grants |= grant
        return grants

    @api.model_create_multi
    def create(self, vals_list):
        company = self.env['res.company']
        for vals in vals_list:
            # The related field is converted before its inverse writes to the company.
            company._check_empty_logotype_upload(vals.get('logotype_file'))
        return super().create(vals_list)

    def write(self, vals):
        self.env['res.company']._check_empty_logotype_upload(vals.get('logotype_file'))
        return super().write(vals)

    @api.model
    def get_values(self):
        res = super(VentorConfigSettings, self).get_values()

        view_with_barcode = self.env.ref(
            'ventor_base.view_location_form_inherit_additional_barcode',
            raise_if_not_found=False
        )
        if view_with_barcode:
            res['add_barcode_on_view'] = view_with_barcode.active

        return res

    def _set_apply_default_lots(self, previous_group):
        operation_type_ids = self.env['stock.picking.type'].search([])
        group_stock_production_lot = previous_group.get('group_stock_production_lot')

        if (
            group_stock_production_lot != self.group_stock_production_lot
            and not self.group_stock_production_lot
        ):
            operation_type_ids.apply_default_lots = False
            ventor_apply_default_lots = self.env['ventor.option.setting'].search(
                [
                    ('technical_name', '=', 'apply_default_lots'),
                ]
            )
            ventor_apply_default_lots.with_context(
                disable_apply_default_lots=True
            ).set_apply_default_lots_fields(self.group_stock_production_lot)

    def _set_packages_fields(self, previous_group):
        operation_type_ids = self.env['stock.picking.type'].search([])
        group_stock_tracking_lot = previous_group.get('group_stock_tracking_lot')

        if group_stock_tracking_lot != self.group_stock_tracking_lot:
            operation_type_ids.manage_packages = self.group_stock_tracking_lot
            operation_type_ids.show_put_in_pack_button = self.group_stock_tracking_lot
            if not self.group_stock_tracking_lot:
                operation_type_ids.show_put_in_pack_button = self.group_stock_tracking_lot
                operation_type_ids.scan_destination_package = self.group_stock_tracking_lot
                operation_type_ids.confirm_source_package = self.group_stock_tracking_lot
                operation_type_ids.allow_creating_new_packages = self.group_stock_tracking_lot

                ventor_packages_settings = self.env['ventor.option.setting'].search(
                    [
                        (
                            'technical_name',
                            'in',
                            (
                                'confirm_source_package',
                                'scan_destination_package',
                                'manage_packages',
                                'allow_creating_new_packages',
                                'pack_all_items',
                                'use_reusable_packages',
                            ),
                        ),
                    ]
                )
                ventor_packages_settings.with_context(
                    disable_package_fields=True
                ).set_related_package_fields(self.group_stock_tracking_lot)
            if self.group_stock_tracking_lot:
                ventor_packages_settings = self.env['ventor.option.setting'].search(
                    [
                        ('technical_name', '=', 'manage_packages'),
                    ]
                )
                ventor_packages_settings.value = self.env.ref('ventor_base.bool_true')

    def _set_manage_product_owner(self, previous_group):
        operation_type_ids = self.env['stock.picking.type'].search([])
        group_stock_tracking_owner = previous_group.get('group_stock_tracking_owner')

        if group_stock_tracking_owner != self.group_stock_tracking_owner:
            operation_type_ids.manage_product_owner = self.group_stock_tracking_owner

            ventor_owner_settings = self.env['ventor.option.setting'].search(
                [
                    ('technical_name', '=', 'manage_product_owner'),
                ]
            )
            ventor_owner_settings.value = self.env.ref('ventor_base.bool_true') if self.group_stock_tracking_owner else self.env.ref('ventor_base.bool_false')

    def set_values(self):
        warning = self._get_outgoing_routing_warning()
        if warning and not self.default_get(['module_outgoing_routing']).get('module_outgoing_routing'):
            raise UserError(warning)
        previous_group = self.default_get(
            [
                'group_stock_tracking_lot',
                'group_stock_tracking_owner',
                'group_stock_production_lot',
            ]
        )
        res = super(VentorConfigSettings, self).set_values()

        view_with_barcode = self.env.ref('ventor_base.view_location_form_inherit_additional_barcode')
        view_with_barcode.active = self.add_barcode_on_view

        # Updating the values of dependent fields
        self.sudo()._set_apply_default_lots(previous_group)
        self.sudo()._set_packages_fields(previous_group)
        self.sudo()._set_manage_product_owner(previous_group)

        return res
