---
title: 認識發動機整流罩渦流產生片 - 為什麼飛機的發動機上，還要裝一片小翅膀？
slug: nacellestrakes
section: knowledge
category: aerodynamics
date: 2027-01-01T21:53:00
author: Bill Lin
thumb: /assets/img/Screenshot 2027-01-01 at 9.29.00 PM.png
excerpt: |-
  搭飛機時，如果你剛好坐在能看見發動機的位置，或許曾經注意到，在發動機外殼的側面，有一片向外突出的三角形小翼。這片看似不起眼的金屬片，其實在飛機起飛與降落時，扮演著相當重要的角色。
  它叫做 Nacelle Strake（發動機整流罩渦流產生片），又稱 Nacelle Chine。
description: 飛機發動機上的小翅膀有什麼作用？認識 Nacelle Strakes（發動機整流罩渦流產生片）的運作原理，了解它如何透過渦流延遲氣流分離、提升主翼升力、改善失速特性，以及為什麼飛機起降時會出現白色螺旋狀雲霧。
featured: false
---

搭飛機時，如果你剛好坐在能看見發動機的位置，或許曾經注意到，在發動機外殼的側面，有一片向外突出的三角形小翼。這片看似不起眼的金屬片，其實在飛機起飛與降落時，扮演著相當重要的角色。

它叫做 **Nacelle Strake（發動機整流罩渦流產生片）**，又稱 Nacelle Chine。

有趣的是，雖然它安裝在發動機上，主要改善的卻是主翼的氣動性能。

***

## 發動機越來越大，帶來新的氣動問題

隨著航空發動機技術的發展，現代民航機普遍採用高旁通比渦輪扇發動機（High Bypass Ratio Turbofan）。為了提升推進效率、降低燃油消耗，發動機的風扇直徑也逐漸增加。然而，越來越大的發動機，也讓飛機設計師面臨新的氣動挑戰。

當飛機處於高攻角（High Angle of Attack）時，流經發動機整流罩的氣流可能發生分離，所產生的尾流（Wake）會向後流經主翼前緣，干擾主翼上表面的氣流。

這可能造成以下結果：

- 主翼上表面的氣流受到干擾
- 氣流提早分離（Flow Separation）
- 發生局部失速（Local Stall）
- 最大升力係數（CLmax）降低
- 失速速度增加

尤其在起飛與降落階段，飛機需要在相對較低的速度下產生足夠的升力，這個問題就顯得格外重要。為了解決這個問題，工程師在發動機上加裝了一片小翼。

## 利用渦流，解決氣流分離

<figure><img src="/assets/img/Screenshot%202027-01-01%20at%209.29.00%20PM.png" alt=""><figcaption>Nacelle Strake (發動機整流罩渦流產生片) 所形成的 Vortex Condensation (渦流凝結)</figcaption></figure>

在航空領域中，我們經常聽到渦流會造成阻力、消耗能量，甚至危及其他飛機的飛航安全。但如果能夠妥善控制渦流，它也能成為相當實用的氣動工具。

Nacelle Strake 的工作原理與機翼上常見的渦流產生器（Vortex Generator）十分相似。

<figure><img src="/assets/img/Screenshot%202027-01-01%20at%209.33.14%20PM.png" alt=""><figcaption>常見於機翼表面的 Vortex Generators，同樣利用渦流控制氣流分離。</figcaption></figure>

當飛機攻角增加時，氣流通過 Nacelle Strake，會產生一道強烈的縱向渦流（Streamwise Vortex），並向後延伸至主翼上表面。這道渦流能夠促進氣流混合，將外層具有較高動量的空氣帶入靠近翼面的低動量氣流中。

<figure><img src="/assets/img/Screenshot%202027-01-01%20at%209.34.52%20PM.png" alt=""><figcaption>Nacelle Strake 氣流模擬圖</figcaption></figure>

而這就涉及空氣動力學中一個非常重要的概念 — **邊界層（Boundary Layer）。**

## 為什麼邊界層如此重要？

受到空氣黏滯性（Viscosity）的影響，越靠近機翼表面的空氣，相對於翼面的流速通常越慢。

緊貼機翼表面的空氣，其相對速度甚至為零，這種現象稱為 **No-Slip Condition（無滑移條件）**。

當空氣流經機翼上表面，通過最低壓力點後，通常會進入壓力逐漸升高的區域，這種現象稱為逆壓力梯度（Adverse Pressure Gradient）。

我們可以想像一輛正在爬坡的腳踏車。如果原本的速度太慢，又沒有足夠的動力，腳踏車就可能停下來，甚至開始往後滑。邊界層內的氣流正是如此。

當靠近翼面的氣流缺乏足夠的動量來抵抗逆壓力梯度時，就可能出現局部逆流（Reverse Flow），進而造成氣流分離。

而 Nacelle Strake 所產生的渦流，就像是替正在爬坡的腳踏車補充動力，讓氣流能夠繼續沿著機翼表面流動。

<figure><img src="/assets/img/Screenshot%202027-01-01%20at%209.37.02%20PM.png" alt=""><figcaption>機翼上的邊界層 (Boundary Layer)</figcaption></figure>

## 有沒有安裝 Nacelle Strake，差別有多大？

透過計算流體力學（Computational Fluid Dynamics，CFD），我們可以更直觀地觀察兩者之間的差異。

Nacelle Strake 除了能夠改善主翼邊界層的動量，也能減少發動機整流罩附近不利的上洗氣流（Upwash），改善吊架（Pylon）與機翼交界處的氣流狀況。當攻角進一步增加時，兩者的差距會更加明顯。

在相同14度攻角下，未安裝 Strake 的機翼上方已經出現大範圍的低總壓區域，而安裝 Strake 後，這個區域明顯縮小。

在部分研究構型中，合理設計的 Nacelle Strake 甚至能夠恢復約60至70%因發動機安裝而損失的最大升力，並使失速攻角增加約3度。

<figure><img src="/assets/img/Screenshot%202027-01-01%20at%209.40.50%20PM.png" alt=""><figcaption>有沒有安裝 Nacelle Strake 的分別</figcaption></figure>

實際改善幅度則取決於機型、發動機安裝位置及整體氣動設計。

## 那麼，巡航時不會增加阻力嗎？

這正是 Nacelle Strake 設計巧妙的地方。

**高速巡航時（Low AOA）**

飛機通常處於較低的攻角，透過適當的安裝位置與角度設計，工程師可以讓這片小翼產生較弱的渦流，盡量減少額外阻力。

**起飛與降落時（High AOA）**

隨著局部氣流角度改變，Nacelle Strake 所產生的渦流會逐漸增強，在最需要的時候發揮作用。

整個過程具有以下特點：

- 不需要電力
- 不需要液壓系統
- 不需要感測器
- 不需要飛行員操作
- 沒有活動零件（一般固定式設計）

僅僅依靠氣流方向的改變，就能自然調節其氣動效果。

這類設計在空氣動力學中稱為 **Passive Flow Control（被動式流場控制）**。

## 起降時常常看到一條白色的細長雲柱從整流罩渦流產生片延伸出去，又是什麼呢？

當 Nacelle Strake 產生渦流時，空氣會繞著渦流中心高速旋轉。為了維持空氣的圓周運動，渦流內部必須存在由外向內的壓力梯度，提供所需要的向心力。因此，**渦流中心（Vortex Core）的靜壓會低於周圍環境。**

當空氣進入低壓區域時，會發生近似絕熱膨脹（Adiabatic Expansion），導致溫度下降。當溫度降至露點之下，水氣則會凝結成小水滴，形成肉眼可見的白色雲柱。

起飛與降落階段，飛機通常具有較大的攻角，Nacelle Strake 產生的渦流也會更加強烈。渦流越強，核心的壓力降通常越大，局部降溫也越明顯。尤其是在陰雨天、低雲、穿越雲層或潮濕的機場附近，空氣可能已經非常接近飽和。這時就非常容易用肉眼觀察到渦流。

此現象稱為**Vortex Condensation（渦流凝結）**，與翼尖渦流是同一個原理。

<figure><img src="/assets/img/Screenshot%202027-01-01%20at%209.51.44%20PM.png" alt=""><figcaption>Vortex Condensation（渦流凝結）</figcaption></figure>

***

航空工程中，許多精巧的設計往往藏在最容易被忽略的地方。一片沒有任何活動零件的小翼，透過對流體力學的巧妙運用，就能改善一架重達數百公噸的客機在低速飛行時的氣動性能。

下次搭飛機時，不妨往窗外看看，找找發動機上的這片小翅膀。

**有時候，為了讓氣流更加穩定，工程師反而需要刻意製造渦流。**
