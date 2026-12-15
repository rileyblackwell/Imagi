<template>
  <DocsLayout>
    <div class="max-w-5xl mx-auto">
      <DocsPageHeader
        badge-text="DOCUMENTATION"
        title="Welcome to Imagi"
        description="Imagi is the open source way to build and deploy apps."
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
            Imagi does two things. You <strong class="ink-strong">build</strong> your app with the AI subscription you
            already pay for, like ChatGPT, and building is free. Then you <strong class="ink-strong">deploy</strong> it:
            when your app is ready, one click puts it online with its own link, and a monthly plan keeps it running.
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
            Imagi is open source, and the apps it builds use React and Django, so the code is yours to read, change and take anywhere.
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
            <span class="text-lg leading-relaxed"><strong class="ink-strong">Connect your AI</strong> — connect your ChatGPT
              plan so Imagi builds with it. You can skip this and connect it later in Settings.</span>
          </li>
          <li class="flex items-start gap-3">
            <div class="checklist__tick mt-2.5" aria-hidden="true"></div>
            <span class="text-lg leading-relaxed"><strong class="ink-strong">Start with a short brief</strong> — name your
              app and say what it is and how it should work, in your own words. Pick a look if you like, then choose
              Create app.</span>
          </li>
          <li class="flex items-start gap-3">
            <div class="checklist__tick mt-2.5" aria-hidden="true"></div>
            <span class="text-lg leading-relaxed"><strong class="ink-strong">Get a first build automatically</strong> — Imagi
              opens your app with its home page in about five seconds, then adds the other pages your business needs as AI agents
              finish them, on top of a working foundation with sign-in built in.</span>
          </li>
          <li class="flex items-start gap-3">
            <div class="checklist__tick mt-2.5" aria-hidden="true"></div>
            <span class="text-lg leading-relaxed"><strong class="ink-strong">Keep building by asking</strong> — ask for
              changes in plain words in the Build workspace; the preview updates as the agents work.</span>
          </li>
          <li class="flex items-start gap-3">
            <div class="checklist__tick mt-2.5" aria-hidden="true"></div>
            <span class="text-lg leading-relaxed"><strong class="ink-strong">Put it online</strong> — when your app is
              ready, choose Deploy and it goes online with its own link.</span>
          </li>
        </ul>
      </section>

      <!-- How Does Imagi Work -->
      <section class="mb-16">
        <h2 class="display display--section">
          How Does Imagi Work?
        </h2>
        <p class="lede lede--section">
          Two steps: build your app, then put it online.
        </p>
        <div class="rule-cols rule-cols--2">
          <DocsCard title="01 Build">
            Describe what you want in plain language and Imagi's AI agents generate the pages, styling, and logic
            for your product—refining it live in an interactive preview, with no coding or server setup required.
            Your own AI does the work.
          </DocsCard>
          <DocsCard title="02 Deploy">
            When your app is ready, one click puts it online with its own link, hosted on Railway with the servers and
            database set up for you. Building is free, and a monthly plan keeps your apps running.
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
            Building is free, and Imagi never bills you for AI. You only pay once your app is online: paid plans start
            at $10 a month.
          </DocsCard>
          <DocsCard title="Bring Your Own AI">
            Connect the ChatGPT plan you already pay for, so there's no extra AI bill. Claude subscriptions can't be
            connected, because Anthropic doesn't let other apps use them.
          </DocsCard>
          <DocsCard title="Room to Grow">
            As your business scales, your app grows with you. Imagi builds it with React and Django—standard,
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
