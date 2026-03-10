import discord
from discord.ext import commands
from discord import app_commands
from discord.ui import View, Button, Select

PAYMENT_INFO = {
    "btc":    "bc1qwfa9ruahw05va09k0cffhhdspurxg2t6wyw3gu",
    "ltc":    "ltc1q834ftkf59qssmvpv4vtzup2sgc9zu24qxms5pa",
    "eth":    "0x4D6eE37b09731e86722AbFC8d46a4c358883242C",
    "xmr":    "49yTTCtgmAXivwbVwRucsm4a4k5Wo9NRMgGg2zupGVNxFsrfS8WXscLSsnjKBDTXDqGNgauJirwwr7DZuFy1LGVeJk99zS4",
}

C = {
    "primary": 0x5865F2,
    "success": 0x57F287,
    "warning": 0xFEE75C,
    "error":   0xED4245,
    "info":    0xEB459E,
}

PER_PAGE = 8  # Produits par page


# ─────────────────────────────────────────────────────────────────────────────
# NAVIGATION : Catégories racines
# ─────────────────────────────────────────────────────────────────────────────

class RootCategoryView(View):
    """Affiche les catégories racines en Select (max 25 options Discord)."""
    def __init__(self, bot, cats):
        super().__init__(timeout=180)
        self.bot = bot

        options = [
            discord.SelectOption(
                label=c["name"],
                value=str(c["id"]),
                emoji=c["emoji"],
                description=(c["description"] or "")[:100]
            ) for c in cats[:25]
        ]
        sel = Select(placeholder="📂 Choisir une catégorie...", options=options)
        sel.callback = self.on_select
        self.add_item(sel)

    async def on_select(self, interaction: discord.Interaction):
        cat_id = int(interaction.data["values"][0])
        cat    = self.bot.db.get_category(cat_id)
        subs   = self.bot.db.get_subcategories(cat_id)

        if subs:
            # Il y a des sous-catégories → afficher la navigation intermédiaire
            embed = discord.Embed(
                title=f"{cat['emoji']} {cat['name']}",
                description=cat["description"] or "Choisissez une sous-catégorie :",
                color=C["primary"]
            )
            for s in subs:
                count = self.bot.db.count_products_in_category(s["id"])
                embed.add_field(
                    name=f"{s['emoji']} {s['name']}",
                    value=f"{s['description'] or ''}\n`{count} produit(s)`",
                    inline=True
                )
            await interaction.response.edit_message(
                embed=embed,
                view=SubCategoryView(self.bot, subs, cat_id)
            )
        else:
            # Pas de sous-catégorie → aller directement aux produits
            await show_products_page(interaction, self.bot, cat_id, page=0, edit=True)


# ─────────────────────────────────────────────────────────────────────────────
# NAVIGATION : Sous-catégories
# ─────────────────────────────────────────────────────────────────────────────

class SubCategoryView(View):
    def __init__(self, bot, subs, parent_id):
        super().__init__(timeout=180)
        self.bot       = bot
        self.parent_id = parent_id

        options = [
            discord.SelectOption(
                label=s["name"],
                value=str(s["id"]),
                emoji=s["emoji"],
                description=(s["description"] or "")[:100]
            ) for s in subs[:25]
        ]
        sel = Select(placeholder="📁 Choisir une sous-catégorie...", options=options)
        sel.callback = self.on_select
        self.add_item(sel)

        btn_back = Button(label="◀ Retour", style=discord.ButtonStyle.secondary, row=1)
        btn_back.callback = self.go_back
        self.add_item(btn_back)

    async def on_select(self, interaction: discord.Interaction):
        sub_id = int(interaction.data["values"][0])
        sub    = self.bot.db.get_category(sub_id)
        deeper = self.bot.db.get_subcategories(sub_id)

        if deeper:
            # Encore un niveau plus profond
            embed = discord.Embed(
                title=f"{sub['emoji']} {sub['name']}",
                description=sub["description"] or "Choisissez une sous-catégorie :",
                color=C["primary"]
            )
            for d in deeper:
                count = self.bot.db.count_products_in_category(d["id"])
                embed.add_field(
                    name=f"{d['emoji']} {d['name']}",
                    value=f"{d['description'] or ''}\n`{count} produit(s)`",
                    inline=True
                )
            await interaction.response.edit_message(
                embed=embed,
                view=SubCategoryView(self.bot, deeper, sub_id)
            )
        else:
            await show_products_page(interaction, self.bot, sub_id, page=0, edit=True)

    async def go_back(self, interaction: discord.Interaction):
        cats = self.bot.db.get_root_categories()
        embed = build_main_embed(cats)
        await interaction.response.edit_message(embed=embed, view=RootCategoryView(self.bot, cats))


# ─────────────────────────────────────────────────────────────────────────────
# LISTE PRODUITS avec pagination
# ─────────────────────────────────────────────────────────────────────────────

async def show_products_page(interaction: discord.Interaction, bot, cat_id: int, page: int, edit=True):
    cat               = bot.db.get_category(cat_id)
    products, total   = bot.db.get_products_paged(cat_id, page, PER_PAGE)
    total_pages       = max(1, -(-total // PER_PAGE))  # ceil division

    embed = discord.Embed(
        title=f"{cat['emoji']} {cat['name']}  (page {page+1}/{total_pages})",
        description=cat["description"] or "",
        color=C["primary"]
    )

    if not products:
        embed.description = "😶 Aucun produit dans cette catégorie pour le moment."
    else:
        for p in products:
            stock_txt = "∞" if p["stock"] == -1 else str(p["stock"])
            embed.add_field(
                name=f"`#{p['id']}` — {p['name']}  •  **{p['price']:.2f} {p['currency']}**",
                value=f"{p['description'] or ''}\n📦 Stock : `{stock_txt}`",
                inline=False
            )

    embed.set_footer(text=f"{total} produit(s) au total • /acheter <id> pour ajouter au panier")
    view = ProductPageView(bot, cat_id, page, total_pages)

    if edit:
        await interaction.response.edit_message(embed=embed, view=view)
    else:
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)


class ProductPageView(View):
    def __init__(self, bot, cat_id: int, page: int, total_pages: int):
        super().__init__(timeout=180)
        self.bot         = bot
        self.cat_id      = cat_id
        self.page        = page
        self.total_pages = total_pages

        # Bouton précédent
        btn_prev = Button(
            label="◀ Précédent", style=discord.ButtonStyle.secondary,
            disabled=(page == 0), row=0
        )
        btn_prev.callback = self.prev_page
        self.add_item(btn_prev)

        # Indicateur de page
        btn_page = Button(
            label=f"{page+1} / {total_pages}",
            style=discord.ButtonStyle.grey, disabled=True, row=0
        )
        self.add_item(btn_page)

        # Bouton suivant
        btn_next = Button(
            label="Suivant ▶", style=discord.ButtonStyle.secondary,
            disabled=(page >= total_pages - 1), row=0
        )
        btn_next.callback = self.next_page
        self.add_item(btn_next)

        # Retour aux catégories
        btn_back = Button(label="◀◀ Catégories", style=discord.ButtonStyle.blurple, row=1)
        btn_back.callback = self.go_home
        self.add_item(btn_back)

        # Ouvrir son panier
        btn_cart = Button(label="🛒 Mon panier", style=discord.ButtonStyle.success, row=1)
        btn_cart.callback = self.open_cart
        self.add_item(btn_cart)

    async def prev_page(self, interaction: discord.Interaction):
        await show_products_page(interaction, self.bot, self.cat_id, self.page - 1, edit=True)

    async def next_page(self, interaction: discord.Interaction):
        await show_products_page(interaction, self.bot, self.cat_id, self.page + 1, edit=True)

    async def go_home(self, interaction: discord.Interaction):
        cats  = self.bot.db.get_root_categories()
        embed = build_main_embed(cats)
        await interaction.response.edit_message(embed=embed, view=RootCategoryView(self.bot, cats))

    async def open_cart(self, interaction: discord.Interaction):
        await send_cart(interaction, self.bot)


# ─────────────────────────────────────────────────────────────────────────────
# PANIER
# ─────────────────────────────────────────────────────────────────────────────

async def send_cart(interaction: discord.Interaction, bot):
    uid  = str(interaction.user.id)
    cart = bot.db.get_cart(uid)
    if not cart:
        await interaction.response.send_message(
            embed=discord.Embed(title="🛒 Panier vide", color=C["warning"]),
            ephemeral=True
        )
        return

    total    = sum(i["price"] * i["quantity"] for i in cart)
    currency = cart[0]["currency"]
    embed    = discord.Embed(title="🛒 Ton panier", color=C["primary"])
    for item in cart:
        subtotal = item["price"] * item["quantity"]
        embed.add_field(
            name=f"`#{item['product_id']}` {item['name']}",
            value=f"{item['quantity']} × {item['price']:.2f} = **{subtotal:.2f} {item['currency']}**",
            inline=False
        )
    embed.add_field(name="💵 Total", value=f"**{total:.2f} {currency}**", inline=False)
    embed.set_footer(text="Clique sur Commander pour procéder au paiement")

    await interaction.response.send_message(
        embed=embed,
        view=CartView(bot, uid, cart),
        ephemeral=True
    )


class CartView(View):
    def __init__(self, bot, user_id, cart):
        super().__init__(timeout=120)
        self.bot     = bot
        self.user_id = user_id
        self.cart    = cart

    @discord.ui.button(label="✅ Commander", style=discord.ButtonStyle.success)
    async def checkout(self, interaction: discord.Interaction, btn: Button):
        if str(interaction.user.id) != self.user_id:
            return await interaction.response.send_message("Ce n'est pas ton panier.", ephemeral=True)
        total    = sum(i["price"] * i["quantity"] for i in self.cart)
        currency = self.cart[0]["currency"]
        embed    = build_checkout_embed(self.cart, total, currency)
        await interaction.response.edit_message(
            embed=embed,
            view=PaymentView(self.bot, self.user_id, self.cart, total, currency)
        )

    @discord.ui.button(label="🗑️ Vider le panier", style=discord.ButtonStyle.danger)
    async def clear(self, interaction: discord.Interaction, btn: Button):
        if str(interaction.user.id) != self.user_id:
            return await interaction.response.send_message("Ce n'est pas ton panier.", ephemeral=True)
        self.bot.db.clear_cart(self.user_id)
        self.bot.db.add_log("CART_CLEARED", self.user_id)
        await interaction.response.edit_message(
            embed=discord.Embed(title="🗑️ Panier vidé", color=C["warning"]),
            view=None
        )


def build_checkout_embed(cart, total, currency):
    embed = discord.Embed(title="🧾 Récapitulatif", color=C["primary"])
    for i in cart:
        embed.add_field(
            name=i["name"],
            value=f"{i['quantity']} × {i['price']:.2f} {i['currency']}",
            inline=False
        )
    embed.add_field(name="💵 Total", value=f"**{total:.2f} {currency}**", inline=False)
    embed.set_footer(text="Choisis ta méthode de paiement ↓")
    return embed


# ─────────────────────────────────────────────────────────────────────────────
# PAIEMENT
# ─────────────────────────────────────────────────────────────────────────────

class PaymentView(View):
    def __init__(self, bot, user_id, cart, total, currency):
        super().__init__(timeout=180)
        self.bot      = bot
        self.user_id  = user_id
        self.cart     = cart
        self.total    = total
        self.currency = currency

    @discord.ui.button(label="₿ Bitcoin",   style=discord.ButtonStyle.grey)
    async def btc(self, i, b):    await self._pay(i, "Bitcoin",  PAYMENT_INFO["btc"])

    @discord.ui.button(label="🪙 Litecoin", style=discord.ButtonStyle.grey)
    async def ltc(self, i, b):    await self._pay(i, "Litecoin", PAYMENT_INFO["ltc"])

    @discord.ui.button(label="🟠 Monero", style=discord.ButtonStyle.grey)
    async def ltc(self, i, b):    await self._pay(i, "Monero", PAYMENT_INFO["xmr"])

    @discord.ui.button(label="⧫ Ethereum", style=discord.ButtonStyle.grey)
    async def eth(self, i, b):    await self._pay(i, "Ethereum", PAYMENT_INFO["eth"])

    async def _pay(self, interaction: discord.Interaction, method: str, address: str):
        order_ids = []
        for item in self.cart:
            oid = self.bot.db.create_order(
                self.user_id, item["product_id"], item["quantity"],
                item["price"] * item["quantity"], item["currency"]
            )
            order_ids.append(oid)
        self.bot.db.clear_cart(self.user_id)
        self.bot.db.add_log("ORDER_CREATED", self.user_id, f"{method} | Orders: {order_ids}")

        ref = "ORDER-" + "-".join(map(str, order_ids))
        embed = discord.Embed(
            title="💰 Instructions de paiement",
            description=f"**Méthode :** {method}\n**Total :** `{self.total:.2f} {self.currency}`",
            color=C["success"]
        )
        embed.add_field(name="📤 Envoyer à",    value=f"`{address}`", inline=False)
        embed.add_field(name="📝 Ta référence", value=f"`{ref}`",     inline=False)
        embed.add_field(
            name="⚠️ Étape suivante",
            value="Utilise `/ticket` et envoie ta **preuve de paiement** avec ta référence.",
            inline=False
        )
        await interaction.response.edit_message(embed=embed, view=None)


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def build_main_embed(cats):
    embed = discord.Embed(
        title="🛍️ Boutique",
        description="Sélectionne une catégorie ci-dessous pour explorer les produits.",
        color=C["primary"]
    )
    for c in cats:
        count = 0  # Sera mis à jour dans la vue
        embed.add_field(
            name=f"{c['emoji']} {c['name']}",
            value=c["description"] or "\u200b",
            inline=True
        )
    embed.set_footer(text="/acheter <id> • /panier • /recherche <mot-clé>")
    return embed


# ─────────────────────────────────────────────────────────────────────────────
# COG
# ─────────────────────────────────────────────────────────────────────────────

class Shop(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="shop", description="Ouvrir la boutique")
    async def shop(self, interaction: discord.Interaction):
        cats = self.bot.db.get_root_categories()
        if not cats:
            return await interaction.response.send_message(
                embed=discord.Embed(
                    title="🛒 Boutique vide",
                    description="Aucune catégorie configurée. Demandez à un admin d'en créer une.",
                    color=C["warning"]
                ), ephemeral=True
            )
        await interaction.response.send_message(
            embed=build_main_embed(cats),
            view=RootCategoryView(self.bot, cats),
            ephemeral=True
        )

    @app_commands.command(name="acheter", description="Ajouter un produit au panier par son ID")
    @app_commands.describe(product_id="ID du produit (visible dans /shop)", quantite="Quantité")
    async def acheter(self, interaction: discord.Interaction, product_id: int, quantite: int = 1):
        p = self.bot.db.get_product(product_id)
        if not p or not p["active"]:
            return await interaction.response.send_message("❌ Produit introuvable.", ephemeral=True)
        if p["stock"] != -1 and p["stock"] < quantite:
            return await interaction.response.send_message(
                f"❌ Stock insuffisant (`{p['stock']}` disponible).", ephemeral=True
            )
        self.bot.db.add_to_cart(str(interaction.user.id), product_id, quantite)
        self.bot.db.add_log("ADD_TO_CART", str(interaction.user.id), f"#{product_id} x{quantite}")

        embed = discord.Embed(
            title="✅ Ajouté au panier !",
            description=f"{p['cat_emoji']} **{p['name']}** × {quantite}\n`{p['price'] * quantite:.2f} {p['currency']}`",
            color=C["success"]
        )
        embed.set_footer(text="Utilise /panier pour commander")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="panier", description="Voir ton panier et commander")
    async def panier(self, interaction: discord.Interaction):
        await send_cart(interaction, self.bot)

    @app_commands.command(name="retirer", description="Retirer un produit de ton panier")
    @app_commands.describe(product_id="ID du produit à retirer")
    async def retirer(self, interaction: discord.Interaction, product_id: int):
        self.bot.db.remove_from_cart(str(interaction.user.id), product_id)
        await interaction.response.send_message("🗑️ Produit retiré.", ephemeral=True)

    @app_commands.command(name="recherche", description="Rechercher un produit dans la boutique")
    @app_commands.describe(mot="Mot-clé à rechercher")
    async def recherche(self, interaction: discord.Interaction, mot: str):
        products, total = self.bot.db.search_products(mot, page=0)
        if not products:
            return await interaction.response.send_message(
                embed=discord.Embed(
                    title=f"🔍 Aucun résultat pour « {mot} »",
                    color=C["warning"]
                ), ephemeral=True
            )
        embed = discord.Embed(
            title=f"🔍 Résultats pour « {mot} » ({total} trouvé(s))",
            color=C["primary"]
        )
        for p in products:
            stock_txt = "∞" if p["stock"] == -1 else str(p["stock"])
            embed.add_field(
                name=f"`#{p['id']}` {p['cat_emoji']} {p['name']}  •  **{p['price']:.2f} {p['currency']}**",
                value=f"{p['description'] or ''}\n📦 Stock : `{stock_txt}` | 📂 {p['cat_name']}",
                inline=False
            )
        embed.set_footer(text="/acheter <id> pour ajouter au panier")
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(Shop(bot))
  
