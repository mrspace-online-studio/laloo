-- Laloo: view-only team members (ekip görüntüleyicileri)
-- Supabase > SQL Editor'e bir kez yapıştırıp Run. Tekrar çalıştırmak zarar vermez.
-- Görüntüleyiciye veritabanında HİÇBİR ek okuma/yazma hakkı vermez; sadece "bu kişi ekipte" kaydı tutar.

create table if not exists public.laloo_viewers (
  user_id uuid primary key references auth.users(id) on delete cascade,
  email text,
  created_at timestamptz not null default now()
);

create table if not exists public.laloo_viewer_invites (
  token_hash text primary key,
  created_by uuid,
  created_at timestamptz not null default now(),
  expires_at timestamptz not null default now() + interval '14 days',
  used_at timestamptz,
  used_by uuid
);

-- Tablolara doğrudan erişim yok; sadece aşağıdaki fonksiyonlar kullanır.
alter table public.laloo_viewers enable row level security;
alter table public.laloo_viewer_invites enable row level security;
revoke all on public.laloo_viewers from anon, authenticated;
revoke all on public.laloo_viewer_invites from anon, authenticated;

-- Giriş yapan kişinin rolü: 'admin', 'viewer' ya da 'none'
create or replace function public.laloo_team_role()
returns text language plpgsql stable security definer set search_path = public as $$
begin
  if auth.uid() is null then return 'none'; end if;
  if public.laloo_is_admin() then return 'admin'; end if;
  if exists (select 1 from public.laloo_viewers where user_id = auth.uid()) then return 'viewer'; end if;
  return 'none';
end $$;

-- Yönetici: tek kişilik davet linki üretir (link sadece bir kez görünür, veritabanında özeti tutulur)
create or replace function public.laloo_create_viewer_invite()
returns text language plpgsql volatile security definer set search_path = public as $$
declare t text;
begin
  if not public.laloo_is_admin() then raise exception 'Only admins can create invite links'; end if;
  t := replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', '');
  insert into public.laloo_viewer_invites(token_hash, created_by)
    values (encode(sha256(convert_to(t, 'UTF8')), 'hex'), auth.uid());
  return t;
end $$;

-- Yeni kişi: hesabını açtıktan sonra linkteki daveti kullanır
create or replace function public.laloo_claim_viewer_invite(p_token text)
returns boolean language plpgsql volatile security definer set search_path = public as $$
declare h text; inv public.laloo_viewer_invites;
begin
  if auth.uid() is null then raise exception 'Please sign in first'; end if;
  if exists (select 1 from public.laloo_viewers where user_id = auth.uid()) then return true; end if;
  h := encode(sha256(convert_to(coalesce(p_token, ''), 'UTF8')), 'hex');
  select * into inv from public.laloo_viewer_invites where token_hash = h for update;
  if inv.token_hash is null or inv.used_at is not null or inv.expires_at < now() then
    raise exception 'This invite link has expired or was already used. Ask Uzay for a new one.';
  end if;
  update public.laloo_viewer_invites set used_at = now(), used_by = auth.uid() where token_hash = h;
  insert into public.laloo_viewers(user_id, email) values (auth.uid(), auth.jwt() ->> 'email')
    on conflict (user_id) do nothing;
  return true;
end $$;

-- Yönetici: ekip görüntüleyicilerinin listesi ve erişimi kaldırma
create or replace function public.laloo_viewer_list()
returns table(user_id uuid, email text, created_at timestamptz)
language plpgsql stable security definer set search_path = public as $$
begin
  if not public.laloo_is_admin() then raise exception 'Only admins can see this list'; end if;
  return query select v.user_id, v.email, v.created_at from public.laloo_viewers v order by v.created_at desc;
end $$;

create or replace function public.laloo_remove_viewer(p_user uuid)
returns boolean language plpgsql volatile security definer set search_path = public as $$
begin
  if not public.laloo_is_admin() then raise exception 'Only admins can remove access'; end if;
  delete from public.laloo_viewers where user_id = p_user;
  return true;
end $$;

revoke all on function public.laloo_team_role() from public, anon;
revoke all on function public.laloo_create_viewer_invite() from public, anon;
revoke all on function public.laloo_claim_viewer_invite(text) from public, anon;
revoke all on function public.laloo_viewer_list() from public, anon;
revoke all on function public.laloo_remove_viewer(uuid) from public, anon;
grant execute on function public.laloo_team_role() to authenticated;
grant execute on function public.laloo_create_viewer_invite() to authenticated;
grant execute on function public.laloo_claim_viewer_invite(text) to authenticated;
grant execute on function public.laloo_viewer_list() to authenticated;
grant execute on function public.laloo_remove_viewer(uuid) to authenticated;
