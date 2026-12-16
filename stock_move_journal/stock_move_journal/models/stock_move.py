import logging

from odoo import _, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_is_zero

_logger = logging.getLogger(__name__)

# Technical name of YOUR required analytic field (on stock.move or stock.picking).
# Change it to the real name (Developer Mode > hover on the field).
ANALYTIC_FIELD = 'x_studio_analytic'


class StockMove(models.Model):
    _inherit = 'stock.move'

    x_account_move_id = fields.Many2one(
        'account.move',
        string="Stock Journal Entry",
        copy=False,
        readonly=True,
        index='btree_not_null',
    )

    # ------------------------------------------------------------------
    # Hook
    # ------------------------------------------------------------------
    def _action_done(self, cancel_backorder=False):
        moves = super()._action_done(cancel_backorder=cancel_backorder)
        # sudo(): the warehouse user has no access rights on account.move
        moves.sudo()._x_create_move_journal_entries()
        return moves

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _x_get_direction(self):
        """Return 'in', 'out' or False (internal / transit moves are ignored)."""
        self.ensure_one()
        src = self.location_id.usage
        dst = self.location_dest_id.usage
        if 'transit' in (src, dst):
            return False
        if dst == 'internal' and src != 'internal':
            return 'in'
        if src == 'internal' and dst != 'internal':
            return 'out'
        return False

    def _x_get_partner(self):
        self.ensure_one()
        return self.picking_id.partner_id or self.partner_id

    def _x_get_analytic_distribution(self):
        """Analytic distribution taken from the move, or from its picking."""
        self.ensure_one()
        record = False
        if ANALYTIC_FIELD in self._fields:
            record = self
        elif self.picking_id and ANALYTIC_FIELD in self.picking_id._fields:
            record = self.picking_id
        if not record:
            return False
        value = record[ANALYTIC_FIELD]
        field = record._fields[ANALYTIC_FIELD]
        if not value:
            return False
        if field.type == 'json':
            # already an analytic distribution dict {"id": percentage}
            return value
        # Many2one / Many2many to account.analytic.account
        return {str(acc.id): 100 for acc in value}

    def _x_get_value(self):
        """Absolute value of the move, taken from the valuation Odoo 19 stores
        on the move itself (field `value`)."""
        self.ensure_one()
        rounding = self.company_id.currency_id.rounding
        value = abs(self.value) if 'value' in self._fields else 0.0
        if float_is_zero(value, precision_rounding=rounding):
            # Fallback only: not accurate for FIFO / AVCO.
            value = abs(self.product_id.standard_price * self.product_qty)
            _logger.warning(
                "stock_move_journal: move %s has no value, using standard price.",
                self.id,
            )
        return value

    def _x_prepare_lines(self):
        """Return the journal item values of a single stock move."""
        self.ensure_one()
        company = self.company_id
        categ = self.product_id.categ_id.with_company(company)
        direction = self._x_get_direction()
        value = self._x_get_value()
        if not direction or float_is_zero(
                value, precision_rounding=company.currency_id.rounding):
            return []

        supplier_side = 'supplier' in (
            self.location_id.usage, self.location_dest_id.usage)
        counter = (categ.x_move_input_account_id if supplier_side
                   else categ.x_move_output_account_id)
        valuation = categ.x_move_valuation_account_id
        if not valuation or not counter:
            raise UserError(_(
                "Please set the valuation / input / output accounts on the "
                "product category '%s' (Stock Move Journal Entries section).",
                categ.display_name,
            ))

        name = "%s - %s" % (
            self.reference or self.name, self.product_id.display_name)
        partner = self._x_get_partner()
        analytic = self._x_get_analytic_distribution()
        val_line = {
            'name': name,
            'partner_id': partner.id or False,
            'analytic_distribution': analytic,
            'account_id': valuation.id,
            'product_id': self.product_id.id,
            'quantity': self.product_qty,
            'debit': value if direction == 'in' else 0.0,
            'credit': value if direction == 'out' else 0.0,
        }
        counter_line = {
            'name': name,
            'partner_id': partner.id or False,
            'analytic_distribution': analytic,
            'account_id': counter.id,
            'product_id': self.product_id.id,
            'quantity': self.product_qty,
            'debit': value if direction == 'out' else 0.0,
            'credit': value if direction == 'in' else 0.0,
        }
        return [(0, 0, val_line), (0, 0, counter_line)]

    # ------------------------------------------------------------------
    # Entry creation: one entry per picking (or per move if no picking)
    # ------------------------------------------------------------------
    def _x_create_move_journal_entries(self):
        groups = {}
        for move in self:
            if move.state != 'done' or move.x_account_move_id:
                continue
            if not move.product_id.is_storable:
                continue
            categ = move.product_id.categ_id.with_company(move.company_id)
            if not categ.x_journal_on_move:
                continue
            if not move._x_get_direction():
                continue
            journal = categ.x_move_journal_id
            if not journal:
                raise UserError(_(
                    "Please set a Stock Move Journal on the product category '%s'.",
                    categ.display_name,
                ))
            key = (move.picking_id.id or -move.id, move.company_id.id, journal.id)
            groups.setdefault(key, self.env['stock.move'])
            groups[key] |= move

        AccountMove = self.env['account.move']
        for (_pick, company_id, journal_id), moves in groups.items():
            lines = []
            for move in moves:
                lines += move._x_prepare_lines()
            if not lines:
                continue
            first = moves[0]
            date = fields.Date.context_today(
                moves, max(moves.mapped('date')))
            entry = AccountMove.with_company(company_id).create({
                'move_type': 'entry',
                'journal_id': journal_id,
                'company_id': company_id,
                'date': date,
                'ref': first.picking_id.name or first.reference or first.name,
                'partner_id': first._x_get_partner().id or False,
                'line_ids': lines,
            })
            entry._post()
            moves.write({'x_account_move_id': entry.id})
