-- SW-82. Install once with the reviewed Games release. No changes to existing member tables.
-- Run inside a transaction. Only the invoker wrapper is exposed to the Data API.
create schema sethigames_private;
revoke all on schema sethigames_private from public, anon, authenticated;
grant usage on schema sethigames_private to authenticated;

create table sethigames_private.players (
    account uuid primary key references auth.users(id) on delete cascade,
    nickname bigint generated always as identity unique
);
create table sethigames_private.credits (
    account uuid references sethigames_private.players(account) on delete cascade,
    played date not null,
    activity text not null,
    xp smallint not null check (xp in (5,10,20)),
    primary key (played, account, activity)
);
alter table sethigames_private.players enable row level security;
alter table sethigames_private.credits enable row level security;
revoke all on all tables in schema sethigames_private from public, anon, authenticated;

-- Only the authenticated caller's own participation and one daily credit per
-- known activity can change. Results contain ranks, aliases and totals only.
create function sethigames_private.league(operation text, activity text)
returns jsonb language plpgsql security definer set search_path = '' as $league$
declare
    who uuid := auth.uid();
    uk_day date := (now() at time zone 'Europe/London')::date;
    monday date := date_trunc('week',uk_day::timestamp)::date;
    joined boolean;
    results jsonb := '[]';
    points smallint;
begin
    if who is null or coalesce((auth.jwt()->>'is_anonymous')::boolean,false)
        or not exists(select 1 from auth.users where id=who and not coalesce(is_anonymous,false)) then
        raise exception 'Sign in with a member account';
    end if;
    if operation = 'join' then
        insert into sethigames_private.players (account) values (who) on conflict do nothing;
    elsif operation = 'leave' then
        delete from sethigames_private.players where account=who;
    elsif operation is null or operation not in ('earn','board','status') then
        raise exception 'Unknown league operation';
    end if;

    select exists(select from sethigames_private.players where account=who) into joined;
    if operation='earn' and joined then
        points := case
            when activity in ('mix','review') then 5
            when activity in ('grow','chart','company','risk','replay') then 10
            when activity in (
                'learn-festival',
                'learn-laptop',
                'learn-commute',
                'learn-rally',
                'learn-debut',
                'learn-desk',
                'learn-cinema',
                'learn-rush',
                'learn-factory',
                'learn-wages',
                'learn-mortgage',
                'learn-roaster',
                'learn-club',
                'learn-stress',
                'learn-mandate',
                'learn-takeover',
                'learn-reverse',
                'learn-bond-desk'
            ) then 20
            when activity in (
                'learn-pay','learn-costs','learn-targets',
                'learn-simple','learn-compound','learn-buying',
                'learn-loan','learn-balance','learn-timing',
                'learn-closes','learn-falls','learn-relative',
                'learn-spread','learn-limits','learn-depth',
                'learn-income','learn-splits','learn-surprise',
                'learn-sales','learn-margins','learn-breakeven',
                'learn-invoice','learn-stockroom','learn-vans',
                'learn-balance-sheet','learn-liquidity','learn-cover',
                'learn-basket','learn-basket-weights','learn-output',
                'learn-basis','learn-transmit','learn-expect',
                'learn-quote','learn-imports','learn-forward',
                'learn-weights','learn-blend','learn-overlap',
                'learn-budget','learn-correlation','learn-tail',
                'learn-rebalance','learn-leverage','learn-performance',
                'learn-eps','learn-ev','learn-peers',
                'learn-pv','learn-npv','learn-terminal',
                'learn-coupon','learn-yields','learn-duration'
            ) then 10
        end;
        if points is null then raise exception 'Unknown activity'; end if;
        delete from sethigames_private.credits where played < monday;
        insert into sethigames_private.credits(account,played,activity,xp)
            values(who,uk_day,activity,points) on conflict do nothing;
    end if;
    if operation in ('board','join','leave') then
        with scores as (
            select p.nickname, p.account=who as me, coalesce(sum(c.xp),0) as xp
            from sethigames_private.players p
            left join sethigames_private.credits c on c.account=p.account and c.played between monday and uk_day
            group by p.account,p.nickname
            having sum(c.xp)>0 or p.account=who
        ), ranked as (
            select *,rank() over (order by xp desc) as place,
                row_number() over(order by xp desc,nickname) as slot from scores
        )
        select coalesce(jsonb_agg(jsonb_build_object(
            'place',place,'nickname','Fox '||nickname,'xp',xp,'me',me
        ) order by slot),'[]'::jsonb) into results from ranked where slot<=20 or me;
    end if;
    return jsonb_build_object('joined',joined,'rows',results);
end;
$league$;
revoke all on function sethigames_private.league(text,text) from public, anon, authenticated;
grant execute on function sethigames_private.league(text,text) to authenticated;

create function public.sethigames_league(operation text, activity text default null)
returns jsonb language sql security invoker set search_path = ''
as $$select sethigames_private.league(operation,activity)$$;
revoke all on function public.sethigames_league(text,text) from public, anon, authenticated;
grant execute on function public.sethigames_league(text,text) to authenticated;
