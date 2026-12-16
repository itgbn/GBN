from odoo import _, models
from odoo.exceptions import UserError
from odoo.tools import float_compare


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def button_validate(self):
        self._x_src_check_stock()
        return super().button_validate()

    def _x_src_check_stock(self):
        """Block validation when a quantity leaves a location that does not
        hold enough stock of the product (even if another branch has it)."""
        problems = []
        for picking in self:
            for move in picking.move_ids:
                product = move.product_id
                if (move.state in ('done', 'cancel')
                        or not product.is_storable
                        or move.location_id.usage != 'internal'
                        or move.quantity <= 0):
                    continue
                needed = move.product_uom._compute_quantity(
                    move.quantity, product.uom_id)
                available = move._x_src_onhand()
                if float_compare(
                        available, needed,
                        precision_rounding=product.uom_id.rounding) < 0:
                    problems.append(_(
                        "%(product)s: needed %(needed)g from %(location)s, "
                        "available there %(available)g.\n   Stock by location: %(by_loc)s",
                        product=product.display_name,
                        needed=needed,
                        location=move.location_id.display_name,
                        available=available,
                        by_loc=move._x_src_by_location_text(),
                    ))
        if problems:
            raise UserError(_(
                "Not enough stock in the source location:\n\n%s\n\n"
                "Create an internal transfer first, or change the source location.",
                "\n\n".join(problems),
            ))
