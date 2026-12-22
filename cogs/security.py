import logging
import time
from collections import defaultdict, deque

import discord
from discord.ext import commands

log = logging.getLogger(__name__)


class SecurityCenter(commands.Cog):
    """Conservative security protections controlled from the owner dashboard.

    Anti-spam removes repeated bursts; anti-raid and anti-nuke currently alert
    moderators only. No automatic bans or mass role/channel changes are made.
    Settings are in-memory and reset when the service restarts.
    """

    def __init__(self, bot):
        self.bot = bot
        self.message_bursts = defaultdict(deque)
        self.join_bursts = defaultdict(deque)
        self.audit_bursts = defaultdict(deque)
        self.alert_cooldowns = {}
        if not hasattr(bot, "security_settings"):
            bot.security_settings = {
                "anti_spam": False,
                "anti_raid": False,
                "anti_nuke": False,
            }

    async def _alert(self, guild, text):
        now = time.monotonic()
        if now - self.alert_cooldowns.get(guild.id, 0) < 10:
            return
        self.alert_cooldowns[guild.id] = now
        me = guild.me
        if not me:
            return
        for channel in guild.text_channels:
            if channel.permissions_for(me).send_messages:
                try:
                    await channel.send(f"⚠️ **HanuBot Security Alert**\n{text}")
                    return
                except discord.HTTPException:
                    continue

    @commands.Cog.listener()
    async def on_message(self, message):
        if not message.guild or message.author.bot:
            return
        if not self.bot.security_settings.get("anti_spam", False):
            return
        if message.author.id == self.bot.settings.owner_id:
            return
        if message.author.guild_permissions.manage_messages or message.author.guild_permissions.administrator:
            return

        key = (message.guild.id, message.author.id)
        now = time.monotonic()
        events = self.message_bursts[key]
        events.append((now, message.content))
        while events and now - events[0][0] > 8:
            events.popleft()

        # Trigger only on a rapid burst of identical messages or 7+ messages in 8s.
        identical = sum(1 for _, content in events if content == message.content)
        if identical >= 4 or len(events) >= 7:
            try:
                await message.delete()
            except discord.Forbidden:
                log.warning("Anti-spam cannot delete messages in guild %s", message.guild.id)
            except discord.HTTPException:
                pass
            events.clear()
            await self._alert(
                message.guild,
                f"Possible spam burst detected from **{message.author}**. Recent message removed when permissions allowed. No ban or timeout was applied.",
            )

    @commands.Cog.listener()
    async def on_member_join(self, member):
        if not self.bot.security_settings.get("anti_raid", False):
            return
        now = time.monotonic()
        events = self.join_bursts[member.guild.id]
        events.append(now)
        while events and now - events[0] > 20:
            events.popleft()
        if len(events) >= 6:
            await self._alert(
                member.guild,
                f"Possible raid detected: **{len(events)} members joined within 20 seconds**. Please review the member list. No automatic kick or ban was applied.",
            )

    async def _check_audit_burst(self, guild, action, label):
        if not self.bot.security_settings.get("anti_nuke", False):
            return
        me = guild.me
        if not me or not me.guild_permissions.view_audit_log:
            return
        try:
            async for entry in guild.audit_logs(limit=5, action=action):
                if (discord.utils.utcnow() - entry.created_at).total_seconds() > 8:
                    continue
                actor = entry.user
                if not actor or actor.bot or actor.id == self.bot.settings.owner_id:
                    continue
                if actor.guild_permissions.administrator:
                    key = (guild.id, actor.id)
                    now = time.monotonic()
                    events = self.audit_bursts[key]
                    events.append(now)
                    while events and now - events[0] > 15:
                        events.popleft()
                    if len(events) >= 3:
                        await self._alert(
                            guild,
                            f"Possible anti-nuke event: **{actor}** performed multiple {label} actions. Check Audit Log immediately. No automatic punishment was applied.",
                        )
                        events.clear()
                break
        except (discord.Forbidden, discord.HTTPException):
            log.warning("Could not inspect audit log for guild %s", guild.id)

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel):
        await self._check_audit_burst(channel.guild, discord.AuditLogAction.channel_delete, "channel deletion")

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role):
        await self._check_audit_burst(role.guild, discord.AuditLogAction.role_delete, "role deletion")

    @commands.Cog.listener()
    async def on_member_ban(self, guild, user):
        await self._check_audit_burst(guild, discord.AuditLogAction.ban, "member ban")


async def setup(bot):
    await bot.add_cog(SecurityCenter(bot))
