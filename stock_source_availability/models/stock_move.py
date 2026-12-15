from odoo import _, api, fields, models
from odoo.tools import float_compare


class StockMove(models.Model):
    _inherit = 'stock.move'

    x_src_qty = fields.Float(
        string="Available at Source",
        compute='_compute_x_src_info',
        digits='Product Unit',
    )
    x_src_by_location = fields.Char(
        string="Stock by Location",
        compute='_compute_x_src_info',
    )
    x_src_short = fields.Boolean(
        string="Short at Source",
        compute='_compute_x_src_info',
    )

    def _x_src_onhand(self):
        """On-hand quantity (product UoM) in the source location and its children."""
        self.ensure_one()
        quants = self.env['stock.quant'].sudo().search([
            ('product_id', '=', self.product_id.id),
            ('location_id', 'child_of', self.location_id.id),
            ('location_id.usage', '=', 'internal'),
        ])
        return sum(quants.mapped('quantity'))

    def _x_src_by_location_text(self):
        """Text such as 'WH/October: 0 | WH/Agouza: 5' for the product."""
        self.ensure_one()
        company_id = self.company_id.id or self.env.company.id
        groups = self.env['stock.quant'].sudo()._read_group(
            [
                ('product_id', '=', self.product_id.id),
                ('location_id.usage', '=', 'internal'),
                ('company_id', '=', company_id),
            ],
            ['location_id'],
            ['quantity:sum'],
        )
        parts = [
            "%s: %g" % (location.display_name, qty)
            for location, qty in groups if qty > 0
        ]
        return " | ".join(parts) or _("No stock in any location")

    @api.depends('product_id', 'location_id', 'product_qty', 'state')
    def _compute_x_src_info(self):
        for move in self:
            move.x_src_qty = 0.0
            move.x_src_by_location = False
            move.x_src_short = False
            product = move.product_id
            if (not product or not product.is_storable
                    or move.location_id.usage != 'internal'
                    or move.state in ('done', 'cancel')):
                continue
            available = move._x_src_onhand()
            move.x_src_qty = available
            move.x_src_by_location = move._x_src_by_location_text()
            move.x_src_short = float_compare(
                available, move.product_qty,
                precision_rounding=product.uom_id.rounding) < 0
