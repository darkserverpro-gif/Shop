import discord
from discord.ext import commands
from discord import app_commands
from discord.ui import View, Button

COLORS = {
    "primary":  0x5865F2,
    "success":  0x57F287,
    "warning":  0xFEE75C,
    "error":    0xED4245,
    "info":     0xEB459E,
}

class CloseTicketView(View):
    def __init__(self, bot):
        super().__init__(timeout=None)
        self.bot = bot

    @discord.ui.button(label="🔒 Fermer le ticket", style=discord.ButtonStyle.danger, custom_id="close_ticket")
    async def close(self, interaction: discord.Interaction, button: Button):
        cfg = self.bot.config
        is_admin = (
            interaction.user.id in cfg.get("admin_ids", []) or
            any(r.id == cfg.get("admin_role_id") for r in interaction.user.roles)
        )
        ticket = self.bot.db.get_ticket_by_channel(str(interaction.channel.id))
        is_owner = ticket and str(interaction.user.id) == ticket["user_id"]

        if not is_admin and not is_owner:
            return await interaction.response.send_message("❌ Accès refusé.", ephemeral=True)

        self.bot.db.close_ticket(str(interaction.channel.id))
        self.bot.db.add_log("TICKET_CLOSED", str(interaction.user.id), f"Channel {interaction.channel.id}")

        await interaction.response.send_message("🔒 Ticket fermé. Suppression dans 5 secondes...")
        await discord.utils.sleep_until(
            discord.utils.utcnow() + discord.utils.parse_time("5s") if False else
            __import__("datetime").datetime.utcnow() + __import__("datetime").timedelta(seconds=5)
        )
        try:
            await interaction.channel.delete(reason="Ticket fermé")
        except:
            pass


class Tickets(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        bot.add_view(CloseTicketView(bot))  # persistent view

    @app_commands.command(name="ticket", description="Ouvrir un ticket de support / paiement")
    @app_commands.describe(order_id="ID de commande associée (optionnel)")
    async def ticket(self, interaction: discord.Interaction, order_id: int = None):
        guild = interaction.guild
        cfg = self.bot.config

        # Trouver catégorie tickets
        ticket_category_id = cfg.get("ticket_category_id")
        category = guild.get_channel(int(ticket_category_id)) if ticket_category_id else None

        # Créer le channel
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user:   discord.PermissionOverwrite(view_channel=True, send_messages=True, attach_files=True),
        }
        admin_role_id = cfg.get("admin_role_id")
        if admin_role_id:
            role = guild.get_role(int(admin_role_id))
            if role:
                overwrites[role] = discord.PermissionOverwrite(view_channel=True, send_messages=True)

        channel_name = f"ticket-{interaction.user.name.lower().replace(' ', '-')}"
        ticket_channel = await guild.create_text_channel(
            channel_name,
            category=category,
            overwrites=overwrites
        )

        # Enregistrer en DB
        tid = self.bot.db.create_ticket(str(interaction.user.id), order_id)
        self.bot.db.update_ticket_channel(tid, str(ticket_channel.id))
        self.bot.db.add_log("TICKET_CREATED", str(interaction.user.id), f"Ticket #{tid}")

        # Message dans le ticket
        embed = discord.Embed(
            title=f"🎫 Ticket #{tid}",
            description=(
                f"Bonjour {interaction.user.mention} !\n\n"
                f"{'📦 Commande associée : **#' + str(order_id) + '**' if order_id else ''}\n"
                "Un membre du staff va te répondre rapidement.\n\n"
                "**Pour valider ta commande**, envoie ici :\n"
                "✅ Ta **preuve de paiement** (screenshot)\n"
                "✅ Ta **référence de commande** (ORDER-XXXX)"
            ),
            color=COLORS["primary"]
        )
        embed.set_footer(text="Clique sur 🔒 pour fermer ce ticket")
        await ticket_channel.send(
            content=f"{interaction.user.mention}",
            embed=embed,
            view=CloseTicketView(self.bot)
        )

        # Ping staff
        if admin_role_id:
            role = guild.get_role(int(admin_role_id))
            if role:
                await ticket_channel.send(f"📣 {role.mention} — nouveau ticket !")

        await interaction.response.send_message(
            f"✅ Ticket créé : {ticket_channel.mention}",
            ephemeral=True
        )

        # Log channel
        log_ch_id = cfg.get("log_channel_id")
        if log_ch_id:
            ch = guild.get_channel(int(log_ch_id))
            if ch:
                await ch.send(embed=discord.Embed(
                    title="🎫 Nouveau ticket",
                    description=f"{interaction.user.mention} a ouvert {ticket_channel.mention}" +
                                (f" pour la commande **#{order_id}**" if order_id else ""),
                    color=COLORS["info"]
                ))


async def setup(bot):
    await bot.add_cog(Tickets(bot))
