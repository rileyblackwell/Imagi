<template>
  <DocsLayout>
    <div class="max-w-5xl mx-auto">
      <DocsPageHeader
        badge-text="DOCUMENTATION"
        title="Welcome to Imagi"
        description="The open source way to build websites and web apps."
      />

      <!-- What is Imagi -->
      <section class="mb-16">
        <h2 class="display display--section">
          What is Imagi?
        </h2>
        <div class="lede space-y-4 text-lg">
          <p>
            Imagi is an open source AI app builder. Each website or web app you make is a
            <strong class="ink-strong">project</strong>. Describe what you want in chat, and Imagi's agents plan and write
            the code while you watch it take shape in a live preview. It's built to be simple, affordable and open, for
            everyone, whether or not you write code.
          </p>
          <p>
            Building is free. Soon you'll be able to put your app online from Imagi on a paid plan, and connect the AI
            accounts you already pay for, like ChatGPT or Gemini.
          </p>
        </div>
      </section>

      <!-- Who is it for -->
      <section class="mb-16">
        <h2 class="display text-3xl sm:text-4xl mb-8">
          Who is it for?
        </h2>
        <div class="rule-cols">
          <DocsCard title="Anyone with an Idea">
            Describe a site or app in plain words and watch it get built. No coding or server setup needed.
          </DocsCard>
          <DocsCard title="Small Businesses & Creators">
            Make the website or web app your business needs, and keep improving it by chatting.
          </DocsCard>
          <DocsCard title="Developers">
            Imagi is open source, and the apps it builds use Vue.js and Django, so the code is yours to read, change and take anywhere.
          </DocsCard>
        </div>
      </section>

      <!-- Getting started -->
      <section class="mb-16">
        <h2 class="display display--section">
          Getting Started
        </h2>
        <ul class="space-y-3">
          <li class="flex items-start gap-3">
            <div class="checklist__tick mt-2.5" aria-hidden="true"></div>
            <span class="text-lg leading-relaxed"><strong class="ink-strong">Create a project</strong> — give your business a
              name, describe what it does, and optionally say how the app should work and the look you want.</span>
          </li>
          <li class="flex items-start gap-3">
            <div class="checklist__tick mt-2.5" aria-hidden="true"></div>
            <span class="text-lg leading-relaxed"><strong class="ink-strong">Get a first build automatically</strong> — Imagi
              opens your app with its home page in about five seconds, then adds the other pages your business needs as AI agents
              finish them, on top of a working foundation with sign-in built in.</span>
          </li>
          <li class="flex items-start gap-3">
            <div class="checklist__tick mt-2.5" aria-hidden="true"></div>
            <span class="text-lg leading-relaxed"><strong class="ink-strong">Keep building by chatting</strong> — open the
              Build workspace and ask for changes; the preview updates as the agents work.</span>
          </li>
        </ul>
      </section>

      <!-- How Does Imagi Work -->
      <section class="mb-16">
        <h2 class="display display--section">
          How Does Imagi Work?
        </h2>
        <p class="lede lede--section">
          You build your app in the Build workspace:
        </p>
        <div class="rule-cols rule-cols--2">
          <DocsCard title="Build">
            Describe what you want in plain language and Imagi's AI agents generate the pages, styling, and logic
            for your product—refining it live in an interactive preview, with no coding or server setup required.
          </DocsCard>
        </div>
      </section>

      <!-- Why Choose Imagi -->
      <section class="mb-16">
        <h2 class="display display--section">
          Why Choose Imagi?
        </h2>
        <p class="lede lede--section">
          Imagi is built on the principle that making software should be accessible to everyone, not just those
          with technical teams and big budgets. Here's what sets us apart:
        </p>
        <div class="rule-cols rule-cols--2">
          <DocsCard title="Open Source">
            Imagi's own code is open source under the MIT License, so anyone can read it, run it and help improve it.
          </DocsCard>
          <DocsCard title="Free to Build, Pay to Deploy">
            Building is free, with $20 of AI usage a week for now. Paid plans from $10 a month, for putting apps online,
            are coming soon. Usage is metered at the AI providers' own list prices with no markup.
          </DocsCard>
          <DocsCard title="Your Own AI Accounts (Coming Soon)">
            Soon you'll connect the AI subscriptions you already pay for and build with them, instead of paying again at
            API prices.
          </DocsCard>
          <DocsCard title="Room to Grow">
            As your business scales, your app grows with you. Imagi builds it with Vue.js and Django—standard,
            widely used open-source frameworks, not a proprietary format.
          </DocsCard>
        </div>
      </section>

      <!-- What's coming -->
      <section class="mb-16">
        <h2 class="display display--section">
          What's Coming
        </h2>
        <p class="lede lede--section">
          These aren't available yet. They're where Imagi is headed:
        </p>
        <div class="rule-cols rule-cols--2">
          <DocsCard title="Connect your AI accounts">
            Build with the ChatGPT, Gemini or other AI subscriptions you already have.
          </DocsCard>
          <DocsCard title="Deploy in a few steps">
            Put your app online from Imagi on Railway, with paid plans from $10 a month.
          </DocsCard>
          <DocsCard title="Mobile apps (later)">
            Build mobile apps as well as websites and web apps.
          </DocsCard>
          <DocsCard title="Import a project (later)">
            Bring an app you've already started into Imagi and keep building it there.
          </DocsCard>
        </div>
      </section>

      <!-- Learn More Section -->
      <section class="mb-16">
        <h2 class="display display--section">
          Learn More
        </h2>
        <p class="lede lede--section">
          Ready to dive deeper? Explore these guides to learn more about using Imagi:
        </p>
        <div class="rule-cols rule-cols--2">
          <DocsNavigationCard
            to="/docs/building"
            title="Building with AI"
            description="Create a project and build your app by chatting with Imagi's AI agents."
          />
          <DocsNavigationCard
            to="/docs/models"
            title="Models & Reasoning"
            description="Choose the right AI model and reasoning effort for each task."
          />
          <DocsNavigationCard
            to="/docs/plans"
            title="Plans & Usage"
            description="See the four plans, from Free to Max, and how AI usage works today."
          />
        </div>
      </section>
    </div>
  </DocsLayout>
</template>

<script setup>
import DocsLayout from '../layouts/DocsLayout.vue';
import { DocsCard, DocsNavigationCard, DocsPageHeader } from '../components';
</script>
