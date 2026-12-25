---
layout: page
title: 旅行好物
permalink: /shop/
kicker: 旅行好物
crumb: 旅行好物
description: 真航線整理的出國實用服務與旅行好物：景點門票、當地行程、旅遊上網 eSIM、搭機用品。
---
<p class="lede">出國前常用的訂票、行程、上網服務，和搭機、旅行用得到的好物，整理在這裡。</p>

<p class="aff-note">本頁連結皆為分潤連結：透過這些連結消費，真航線可能獲得分潤，你付的價格不會因此改變。真航線不經手任何訂單，訂購、付款、退改與客服都由各服務商負責。</p>

{%- assign aff = site.data.affiliates.partners | where: "show", true -%}
<div class="aff-grid aff-page">
{%- for p in aff -%}
  <a class="aff-card" href="{{ p.url }}" target="_blank" rel="sponsored nofollow noopener" data-aff="{{ p.name | slugify }}">
    <span class="aff-top"><span class="aff-name">{{ p.name }}</span><span class="aff-tag">{{ p.tag }}</span></span>
    <span class="aff-title">{{ p.title }}</span>
    <span class="aff-desc">{{ p.desc }}</span>
    <span class="aff-cta">{{ p.cta }} <span aria-hidden="true">→</span></span>
  </a>
{%- endfor -%}
</div>

<h2 class="klk-sec">Klook 熱門目的地行程</h2>
{%- assign kw = site.data.affiliates.klook_widgets | where: "show", true -%}
{%- for w in kw -%}
{% include klook-widget.html key=w.key %}
{%- endfor -%}
{% include klook-script.html %}
