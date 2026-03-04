import discord
from discord.ext import commands
from discord import app_commands

COLORS = {
    "primary":  0x5865F2,
    "success":  0x57F287,
    "warning":  0xFEE75C,
    "error":    0xED4245,
}

STATUS_EMOJI = {
    "pending":   "⏳",
    "completed": "✅",
    "refused":   "❌",
}

class History(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="historique", description="Voir ton historique d'achats")
    async def historique(self, interaction: discord.Interaction):
        orders = self.bot.db.get_user_orders(str(interaction.user.id))
        if not orders:
            return await interaction.response.send_message(
                embed=discord.Embed(
                    title="📋 Historique vide",
                    description="Tu n'as encore passé aucune commande.",
                    color=COLORS["warning"]
                ),
                ephemeral=True
            )

        embed = discord.Embed(
            title="📋 Ton historique de commandes",
            color=COLORS["primary"]
        )
        embed.set_author(name=interaction.user.display_name, icon_url=interaction.user.display_avatar.url)

        for order in orders[:10]:
            emoji  = STATUS_EMOJI.get(order["status"], "❓")
            embed.add_field(
                name=f"{emoji} Commande #{order['id']} — {order['name']}",
                value=(
                    f"Quantité : {order['quantity']} | Total : **{order['total_price']:.2f} {order['currency']}**\n"
                    f"Statut : `{order['status']}` | {order['created_at'][:10]}"
                ),
                inline=False
            )

        if len(orders) > 10:
            embed.set_footer(text=f"Affichage des 10 dernières commandes sur {len(orders)}")

        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="commande", description="Voir le détail d'une commande")
    @app_commands.describe(order_id="ID de la commande")
    async def commande(self, interaction: discord.Interaction, order_id: int):
        order = self.bot.db.get_order(order_id)
        if not order or order["user_id"] != str(interaction.user.id):
            # Admins peuvent voir toutes les commandes
            cfg = self.bot.config
            is_admin = (
                interaction.user.id in cfg.get("admin_ids", []) or
                any(r.id == cfg.get("admin_role_id") for r in interaction.user.roles)
            )
            if not is_admin:
                return await interaction.response.send_message("❌ Commande introuvable.", ephemeral=True)

        if not order:
            return await interaction.response.send_message("❌ Commande introuvable.", ephemeral=True)

        emoji = STATUS_EMOJI.get(order["status"], "❓")
        embed = discord.Embed(
            title=f"{emoji} Commande #{order['id']}",
            color=COLORS["success"] if order["status"] == "completed" else COLORS["primary"]
        )
        embed.add_field(name="Produit",    value=order["name"],                  inline=True)
        embed.add_field(name="Quantité",   value=str(order["quantity"]),         inline=True)
        embed.add_field(name="Total",      value=f"{order['total_price']:.2f} {order['currency']}", inline=True)
        embed.add_field(name="Statut",     value=f"`{order['status']}`",         inline=True)
        embed.add_field(name="Référence",  value=order["payment_ref"] or "N/A",  inline=True)
        embed.add_field(name="Date",       value=order["created_at"][:19],       inline=True)
        if order["file_url"]:
            embed.add_field(name="📁 Fichier", value=order["file_url"], inline=False)

        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(History(bot))
