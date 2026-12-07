from odoo import fields, models


class ProductCategory(models.Model):
    _inherit = 'product.category'

    x_journal_on_move = fields.Boolean(
        string="Journal Entry on Stock Move",
        company_dependent=True,
        help="Post an accounting entry when a transfer of a product of this "
             "category is validated.",
    )
    x_move_journal_id = fields.Many2one(
        'account.journal',
        string="Stock Move Journal",
        company_dependent=True,
        domain="[('type', '=', 'general')]",
    )
    x_move_valuation_account_id = fields.Many2one(
        'account.account',
        string="Stock Valuation Account (per move)",
        company_dependent=True,
    )
    x_move_input_account_id = fields.Many2one(
        'account.account',
        string="Stock Input Account (per move)",
        company_dependent=True,
        help="Counterpart for receipts / supplier returns. "
             "Set the category Expense Account to this same account so that "
             "vendor bills clear it.",
    )
    x_move_output_account_id = fields.Many2one(
        'account.account',
        string="Stock Output Account (per move)",
        company_dependent=True,
        help="Counterpart for deliveries, customer returns and other moves "
             "(e.g. Cost of Sales).",
    )
