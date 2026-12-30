alter table public.sethiway_member_workspace
  drop constraint sethiway_member_workspace_kind_check,
  add constraint sethiway_member_workspace_kind_check
    check (kind in ('layout', 'paper_portfolios', 'virtual_portfolios'));
