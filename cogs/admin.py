import discord
from discord.ext import commands
from discord import app_commands
from discord.ui import View, Button, Select, Modal, TextInput

C = {
    "primary": 0x5865F2,
    "success": 0x57F287,
    "warning": 0xFEE75C,
    "error":   0xED4245,
    "info":    0xEB459E,
}

# ─────────────────────────────────────────────────────────────────────────────
# Vérification admin
# ─────────────────────────────────────────────────────────────────────────────

def is_admin():
    async def predicate(interaction: discord.Interaction):
        cfg = interaction.client.config
        if interaction.user.id in cfg.get("admin_ids", []):
            return True
        rid = cfg.get("admin_role_id")
        if rid and any(r.id == int(rid) for r in interaction.user.roles):
            return True
        await interaction.response.send_message("❌ Accès refusé.", ephemeral=True)
        return False
    return app_commands.check(predicate)


# ─────────────────────────────────────────────────────────────────────────────
# Modals
# ─────────────────────────────────────────────────────────────────────────────

class AddCategoryModal(Modal, title="➕ Nouvelle catégorie"):
    name        = TextInput(label="Nom",          max_length=50)
    emoji       = TextInput(label="Emoji",         default="📦", max_length=5)
    description = TextInput(label="Description",   style=discord.TextStyle.paragraph,
                            max_length=200, required=False)
    position    = TextInput(label="Position (ordre d'affichage)", default="0", max_length=3)

    def __init__(self, bot, parent_id=None, parent_name=None):
        super().__init__()
        self.bot        = bot
        self.parent_id  = parent_id
        self.parent_name = parent_name

    async def on_submit(self, interaction: discord.Interaction):
        try:
            pos = int(self.position.value)
        except ValueError:
            pos = 0

        cid = self.bot.db.add_category(
            self.name.value, self.emoji.value,
            self.description.value or "", self.parent_id, pos
        )
        self.bot.db.add_log("CAT_ADDED", str(interaction.user.id),
                            f"#{cid} '{self.name.value}' parent={self.parent_id}")

        path = f" → {self.parent_name}" if self.parent_name else " (racine)"
        embed = discord.Embed(
            title="✅ Catégorie créée",
            description=f"{self.emoji.value} **{self.name.value}**{path}\nID : `{cid}`",
            color=C["success"]
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        await _log_to_channel(self.bot, interaction.guild,
                              f"📂 Catégorie créée : **{self.name.value}** (#{cid}) par {interaction.user.mention}")


class AddProductModal(Modal, title="➕ Nouveau produit"):
    name        = TextInput(label="Nom du produit",   max_length=100)
    description = TextInput(label="Description",       style=discord.TextStyle.paragraph,
                            max_length=500, required=False)
    price       = TextInput(label="Prix (ex: 4.99)",  max_length=20)
    currency    = TextInput(label="Devise",            default="EUR", max_length=10)

    def __init__(self, bot, category_id, category_name, stock=-1, role_id=None, file_url=None):
        super().__init__()
        self.bot           = bot
        self.category_id   = category_id
        self.category_name = category_name
        self.stock         = stock
        self.role_id       = role_id
        self.file_url      = file_url

    async def on_submit(self, interaction: discord.Interaction):
        try:
            price_val = float(self.price.value.replace(",", "."))
        except ValueError:
            return await interaction.response.send_message("❌ Prix invalide.", ephemeral=True)

        pid = self.bot.db.add_product(
            self.name.value, self.description.value or "", price_val,
            self.currency.value.upper(), self.category_id,
            self.stock, self.role_id, self.file_url
        )
        self.bot.db.add_log("PRODUCT_ADDED", str(interaction.user.id),
                            f"#{pid} '{self.name.value}' cat={self.category_id}")

        embed = discord.Embed(
            title="✅ Produit ajouté !",
            description=f"**#{pid} — {self.name.value}**\n📂 {self.category_name} | {price_val:.2f} {self.currency.value.upper()}",
            color=C["success"]
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        await _log_to_channel(self.bot, interaction.guild,
                              f"📦 Produit ajouté : **{self.name.value}** (#{pid}) dans *{self.category_name}* par {interaction.user.mention}")


# ─────────────────────────────────────────────────────────────────────────────
# Vue de sélection de catégorie pour ajouter un produit
# ─────────────────────────────────────────────────────────────────────────────

class CategoryPickerView(View):
    """Permet à l'admin de choisir la catégorie avant d'ouvrir le modal produit."""
    def __init__(self, bot, stock, role_id, file_url):
        super().__init__(timeout=120)
        self.bot      = bot
        self.stock    = stock
        self.role_id  = role_id
        self.file_url = file_url
        self._build_select()

    def _build_select(self):
        self.clear_items()
        cats = self.bot.db.get_all_categories_flat()
        if not cats:
            return

        options = []
        for c in cats[:25]:
            prefix = "  └ " if c["parent_id"] else ""
            options.append(discord.SelectOption(
                label=f"{prefix}{c['name']}",
                value=str(c["id"]),
                emoji=c["emoji"],
                description=f"ID #{c['id']}" + (f" | Sous-cat de {c['parent_name']}" if c["parent_name"] else " | Catégorie principale")
            ))

        sel = Select(placeholder="📂 Choisir la catégorie du produit...", options=options)
        sel.callback = self.on_select
        self.add_item(sel)

    async def on_select(self, interaction: discord.Interaction):
        cat_id = int(interaction.data["values"][0])
        cat    = self.bot.db.get_category(cat_id)
        await interaction.response.send_modal(
            AddProductModal(self.bot, cat_id, cat["name"], self.stock, self.role_id, self.file_url)
        )


# ─────────────────────────────────────────────────────────────────────────────
# Vue de sélection de catégorie parente (pour créer une sous-cat)
# ─────────────────────────────────────────────────────────────────────────────

class ParentCategoryPickerView(View):
    def __init__(self, bot):
        super().__init__(timeout=120)
        self.bot = bot

        cats = bot.db.get_root_categories()
        options = [discord.SelectOption(label=c["name"], value=str(c["id"]), emoji=c["emoji"]) for c in cats[:25]]

        if options:
            sel = Select(placeholder="📂 Choisir la catégorie parente...", options=options)
            sel.callback = self.on_select
            self.add_item(sel)

        btn = Button(label="➕ Créer catégorie racine (sans parent)", style=discord.ButtonStyle.secondary, row=1)
        btn.callback = self.no_parent
        self.add_item(btn)

    async def on_select(self, interaction: discord.Interaction):
        parent_id   = int(interaction.data["values"][0])
        parent      = self.bot.db.get_category(parent_id)
        await interaction.response.send_modal(AddCategoryModal(self.bot, parent_id, parent["name"]))

    async def no_parent(self, interaction: discord.Interaction):
        await interaction.response.send_modal(AddCategoryModal(self.bot))


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

async def _log_to_channel(bot, guild, message: str):
    cid = bot.config.get("log_channel_id")
    if cid and guild:
        ch = guild.get_channel(int(cid))
        if ch:
            await ch.send(embed=discord.Embed(description=message, color=C["info"]))


# ─────────────────────────────────────────────────────────────────────────────
# COG
# ─────────────────────────────────────────────────────────────────────────────

class Admin(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    admin = app_commands.Group(name="admin", description="Commandes administrateur")

    # ── Catégories ────────────────────────────────────────────────────────────

    @admin.command(name="cat-ajouter", description="Créer une catégorie ou sous-catégorie")
    @is_admin()
    async def cat_ajouter(self, interaction: discord.Interaction):
        cats = self.bot.db.get_root_categories()
        if not cats:
            # Pas encore de catégorie → créer directement une racine
            await interaction.response.send_modal(AddCategoryModal(self.bot))
        else:
            embed = discord.Embed(
                title="📂 Créer une catégorie",
                description="Choisis d'abord une **catégorie parente** pour créer une sous-catégorie,\nou clique sur le bouton pour créer une catégorie racine.",
                color=C["primary"]
            )
            await interaction.response.send_message(embed=embed, view=ParentCategoryPickerView(self.bot), ephemeral=True)

    @admin.command(name="cat-supprimer", description="Supprimer une catégorie (et ses produits)")
    @app_commands.describe(category_id="ID de la catégorie à supprimer")
    @is_admin()
    async def cat_supprimer(self, interaction: discord.Interaction, category_id: int):
        cat = self.bot.db.get_category(category_id)
        if not cat:
            return await interaction.response.send_message("❌ Catégorie introuvable.", ephemeral=True)
        count = self.bot.db.count_products_in_category(category_id)
        embed = discord.Embed(
            title="⚠️ Confirmation",
            description=f"Supprimer **{cat['emoji']} {cat['name']}** ?\nCela désactivera aussi **{count} produit(s)** et toutes ses sous-catégories.",
            color=C["warning"]
        )
        view = ConfirmDeleteCatView(self.bot, category_id, cat["name"], interaction)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

    @admin.command(name="cat-liste", description="Voir toutes les catégories")
    @is_admin()
    async def cat_liste(self, interaction: discord.Interaction):
        cats = self.bot.db.get_all_categories_flat()
        if not cats:
            return await interaction.response.send_message("Aucune catégorie.", ephemeral=True)

        embed = discord.Embed(title="📂 Arborescence des catégories", color=C["primary"])
        for c in cats:
            prefix     = "  └─ " if c["parent_id"] else "📁 "
            parent_txt = f" *(sous-cat de {c['parent_name']})*" if c["parent_name"] else ""
            count      = self.bot.db.count_products_in_category(c["id"])
            status     = "✅" if c["active"] else "❌"
            embed.add_field(
                name=f"{status} {prefix}{c['emoji']} {c['name']}{parent_txt}  `#{c['id']}`",
                value=f"`{count}` produit(s)",
                inline=False
            )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    # ── Produits ──────────────────────────────────────────────────────────────

    @admin.command(name="produit-ajouter", description="Ajouter un produit à une catégorie")
    @app_commands.describe(
        stock="Stock dispo (-1 = illimité)",
        role_id="ID du rôle Discord à attribuer après achat",
        file_url="URL du fichier/lien envoyé après achat"
    )
    @is_admin()
    async def produit_ajouter(self, interaction: discord.Interaction,
                               stock: int = -1, role_id: str = None, file_url: str = None):
        cats = self.bot.db.get_all_categories_flat()
        if not cats:
            return await interaction.response.send_message(
                "❌ Crée d'abord une catégorie avec `/admin cat-ajouter`.", ephemeral=True
            )
        embed = discord.Embed(
            title="📦 Ajouter un produit",
            description="Sélectionne la catégorie dans laquelle ajouter le produit.",
            color=C["primary"]
        )
        await interaction.response.send_message(
            embed=embed,
            view=CategoryPickerView(self.bot, stock, role_id, file_url),
            ephemeral=True
        )

    @admin.command(name="produit-supprimer", description="Désactiver un produit")
    @app_commands.describe(product_id="ID du produit")
    @is_admin()
    async def produit_supprimer(self, interaction: discord.Interaction, product_id: int):
        p = self.bot.db.get_product(product_id)
        if not p:
            return await interaction.response.send_message("❌ Produit introuvable.", ephemeral=True)
        self.bot.db.remove_product(product_id)
        self.bot.db.add_log("PRODUCT_REMOVED", str(interaction.user.id), f"#{product_id} {p['name']}")
        await interaction.response.send_message(f"🗑️ Produit **#{product_id} — {p['name']}** désactivé.", ephemeral=True)
        await _log_to_channel(self.bot, interaction.guild,
                              f"🗑️ Produit supprimé : **{p['name']}** (#{product_id}) par {interaction.user.mention}")

    @admin.command(name="produits", description="Lister tous les produits (paginé)")
    @app_commands.describe(page="Numéro de page (défaut: 1)")
    @is_admin()
    async def produits(self, interaction: discord.Interaction, page: int = 1):
        rows, total = self.bot.db.get_all_products_admin(page=page - 1)
        total_pages = max(1, -(-total // 10))
        embed = discord.Embed(
            title=f"📦 Tous les produits  (page {page}/{total_pages})",
            description=f"{total} produit(s) actifs au total",
            color=C["primary"]
        )
        for p in rows:
            stock = "∞" if p["stock"] == -1 else str(p["stock"])
            embed.add_field(
                name=f"`#{p['id']}` {p['cat_emoji']} {p['name']}",
                value=f"📂 {p['cat_name']} | {p['price']:.2f} {p['currency']} | Stock: {stock}",
                inline=False
            )
        if not rows:
            embed.description = "Aucun produit."
        await interaction.response.send_message(embed=embed, ephemeral=True)

    # ── Commandes ─────────────────────────────────────────────────────────────

    @admin.command(name="commandes-pending", description="Voir les commandes en attente")
    @is_admin()
    async def commandes_pending(self, interaction: discord.Interaction):
        rows, total = self.bot.db.get_pending_orders()
        embed = discord.Embed(
            title=f"⏳ Commandes en attente ({total})",
            color=C["warning"]
        )
        for o in rows:
            embed.add_field(
                name=f"Commande #{o['id']} — {o['product_name']}",
                value=f"User: <@{o['user_id']}> | Total: **{o['total_price']:.2f} {o['currency']}** | {o['created_at'][:10]}",
                inline=False
            )
        if not rows:
            embed.description = "Aucune commande en attente. ✅"
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @admin.command(name="valider", description="Valider une commande manuellement")
    @app_commands.describe(order_id="ID de la commande", reference="Référence du paiement reçu")
    @is_admin()
    async def valider(self, interaction: discord.Interaction, order_id: int, reference: str = "MANUAL"):
        order = self.bot.db.get_order(order_id)
        if not order:
            return await interaction.response.send_message("❌ Commande introuvable.", ephemeral=True)

        self.bot.db.update_order_status(order_id, "completed", reference)
        self.bot.db.update_stock(order["product_id"], -order["quantity"])
        self.bot.db.add_log("ORDER_VALIDATED", str(interaction.user.id), f"Order #{order_id}")

        try:
            buyer = await self.bot.fetch_user(int(order["user_id"]))
            dm = discord.Embed(
                title="✅ Commande validée !",
                description=f"Ta commande **#{order_id} — {order['name']}** a été confirmée.",
                color=C["success"]
            )
            if order["file_url"]:
                dm.add_field(name="📁 Ton accès", value=order["file_url"], inline=False)
            await buyer.send(embed=dm)

            if order["role_id"] and interaction.guild:
                member = interaction.guild.get_member(int(order["user_id"]))
                role   = interaction.guild.get_role(int(order["role_id"]))
                if member and role:
                    await member.add_roles(role)
        except Exception:
            pass

        await interaction.response.send_message(f"✅ Commande **#{order_id}** validée.", ephemeral=True)
        await _log_to_channel(self.bot, interaction.guild,
                              f"✅ Commande **#{order_id}** ({order['name']}) validée par {interaction.user.mention}")

    @admin.command(name="refuser", description="Refuser une commande")
    @app_commands.describe(order_id="ID de la commande", raison="Raison du refus")
    @is_admin()
    async def refuser(self, interaction: discord.Interaction, order_id: int, raison: str = "Non spécifiée"):
        order = self.bot.db.get_order(order_id)
        if not order:
            return await interaction.response.send_message("❌ Commande introuvable.", ephemeral=True)
        self.bot.db.update_order_status(order_id, "refused")
        self.bot.db.add_log("ORDER_REFUSED", str(interaction.user.id), f"#{order_id}: {raison}")
        try:
            buyer = await self.bot.fetch_user(int(order["user_id"]))
            await buyer.send(embed=discord.Embed(
                title="❌ Commande refusée",
                description=f"Commande **#{order_id}** refusée.\n**Raison :** {raison}",
                color=C["error"]
            ))
        except Exception:
            pass
        await interaction.response.send_message(f"❌ Commande **#{order_id}** refusée.", ephemeral=True)

    @admin.command(name="logs", description="Voir les derniers logs")
    @app_commands.describe(limite="Nombre de logs à afficher (max 25)")
    @is_admin()
    async def logs(self, interaction: discord.Interaction, limite: int = 20):
        logs = self.bot.db.get_logs(min(limite, 25))
        embed = discord.Embed(title="📋 Logs récents", color=C["info"])
        for log in logs:
            import datetime
            try:
                ts = int(datetime.datetime.fromisoformat(log["created_at"]).timestamp())
                time_str = f"<t:{ts}:R>"
            except Exception:
                time_str = log["created_at"][:16]
            embed.add_field(
                name=f"`{log['action']}`  {time_str}",
                value=f"User: {f'<@{log[chr(117)+ chr(115)+chr(101)+chr(114)+ chr(95)+chr(105)+chr(100)]}>' if log['user_id'] else 'N/A'} | {log['details'] or ''}",
                inline=False
            )
        if not logs:
            embed.description = "Aucun log."
        await interaction.response.send_message(embed=embed, ephemeral=True)


# ─────────────────────────────────────────────────────────────────────────────
# Vue de confirmation suppression catégorie
# ─────────────────────────────────────────────────────────────────────────────

class ConfirmDeleteCatView(View):
    def __init__(self, bot, cat_id, cat_name, orig_interaction):
        super().__init__(timeout=30)
        self.bot             = bot
        self.cat_id          = cat_id
        self.cat_name        = cat_name
        self.orig_interaction = orig_interaction

    @discord.ui.button(label="✅ Confirmer la suppression", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, btn: Button):
        self.bot.db.remove_category(self.cat_id)
        self.bot.db.add_log("CAT_REMOVED", str(interaction.user.id), f"#{self.cat_id} {self.cat_name}")
        await interaction.response.edit_message(
            embed=discord.Embed(
                title="🗑️ Catégorie supprimée",
                description=f"**{self.cat_name}** et tous ses produits ont été désactivés.",
                color=C["warning"]
            ), view=None
        )
        await _log_to_channel(self.bot, interaction.guild,
                              f"🗑️ Catégorie supprimée : **{self.cat_name}** (#{self.cat_id}) par {interaction.user.mention}")

    @discord.ui.button(label="Annuler", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, btn: Button):
        await interaction.response.edit_message(
            embed=discord.Embed(title="✖️ Annulé", color=C["primary"]), view=None
        )


async def setup(bot):
    await bot.add_cog(Admin(bot))
