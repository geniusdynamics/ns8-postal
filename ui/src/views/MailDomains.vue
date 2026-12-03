<!--
  Copyright (C) 2026 Genius Dynamics
  SPDX-License-Identifier: GPL-3.0-or-later

  Mail domains and their DNS records (pypkg/maildns.py). The same page is
  in ns8-mailcow, ns8-carbonio and ns8-postal. Actions: list-domains,
  configure-mail-domains, publish-dns-records.
-->
<template>
  <cv-grid fullWidth>
    <cv-row>
      <cv-column class="page-title">
        <h2>{{ $t("mail_domains.title") }}</h2>
      </cv-column>
    </cv-row>
    <cv-row v-if="error.listDomains">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('action.list-domains')"
          :description="error.listDomains"
          :showCloseButton="false"
        />
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <cv-tile light>
          <h4 class="mg-bottom">{{ $t("mail_domains.settings") }}</h4>
          <p class="mg-bottom helper maxwidth">
            {{ $t("mail_domains.settings_description") }}
          </p>
          <cv-form @submit.prevent="configureMailDomains">
            <NsTextInput
              :label="$t('mail_domains.parsedmarc_module')"
              placeholder="parsedmarc1"
              v-model.trim="form.parsedmarc_module"
              :helper-text="$t('mail_domains.parsedmarc_module_helper')"
              :invalid-message="error.parsedmarc_module"
              :disabled="busy"
              class="mg-bottom maxwidth"
              ref="parsedmarc_module"
            />
            <NsTextInput
              :label="$t('mail_domains.dmarc_tenant')"
              v-model.trim="form.dmarc_tenant"
              :helper-text="$t('mail_domains.dmarc_tenant_helper')"
              :invalid-message="error.dmarc_tenant"
              :disabled="busy"
              class="mg-bottom maxwidth"
              ref="dmarc_tenant"
            />
            <cv-toggle
              value="dnsPublish"
              :label="$t('mail_domains.dns_publish')"
              v-model="form.dns_publish"
              :disabled="busy"
              class="mg-bottom"
            >
              <template slot="text-left">{{
                $t("mail_domains.disabled")
              }}</template>
              <template slot="text-right">{{
                $t("mail_domains.enabled")
              }}</template>
            </cv-toggle>
            <p class="mg-bottom helper maxwidth">
              {{ $t("mail_domains.dns_publish_helper") }}
            </p>
            <cv-select
              :label="$t('mail_domains.dmarc_policy')"
              v-model="form.dmarc_policy"
              :disabled="busy"
              class="mg-bottom maxwidth"
            >
              <cv-select-option value="none">{{
                $t("mail_domains.policy_none")
              }}</cv-select-option>
              <cv-select-option value="quarantine">{{
                $t("mail_domains.policy_quarantine")
              }}</cv-select-option>
              <cv-select-option value="reject">{{
                $t("mail_domains.policy_reject")
              }}</cv-select-option>
            </cv-select>
            <NsTextInput
              :label="$t('mail_domains.dmarc_rua')"
              placeholder="dmarc@reports.example.net"
              v-model.trim="form.dmarc_rua"
              :helper-text="$t('mail_domains.dmarc_rua_helper')"
              :invalid-message="error.dmarc_rua"
              :disabled="busy"
              class="mg-bottom maxwidth"
              ref="dmarc_rua"
            />
            <NsTextInput
              :label="$t('mail_domains.tls_rpt_rua')"
              placeholder="tls@reports.example.net"
              v-model.trim="form.tls_rpt_rua"
              :helper-text="$t('mail_domains.tls_rpt_rua_helper')"
              :invalid-message="error.tls_rpt_rua"
              :disabled="busy"
              class="mg-bottom maxwidth"
              ref="tls_rpt_rua"
            />
            <NsInlineNotification
              v-if="error.configureMailDomains"
              kind="error"
              :title="$t('action.configure-mail-domains')"
              :description="error.configureMailDomains"
              :showCloseButton="false"
            />
            <NsButton
              kind="primary"
              :icon="Save20"
              :loading="loading.configureMailDomains"
              :disabled="busy"
              >{{ $t("mail_domains.save") }}</NsButton
            >
          </cv-form>
        </cv-tile>
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <cv-tile light>
          <h4 class="mg-bottom">{{ $t("mail_domains.dns_records") }}</h4>
          <p class="mg-bottom helper maxwidth">
            {{
              dnsPublished
                ? $t("mail_domains.last_published", {
                    time: formatTime(dnsPublished),
                  })
                : $t("mail_domains.never_published")
            }}
          </p>
          <div class="mg-bottom">
            <NsButton
              kind="secondary"
              :icon="View20"
              :loading="loading.preview"
              :disabled="busy"
              @click="publishDnsRecords(true)"
              class="mg-right"
              >{{ $t("mail_domains.preview") }}</NsButton
            >
            <NsButton
              kind="primary"
              :icon="Upload20"
              :loading="loading.publish"
              :disabled="busy || !settings.dns_publish"
              @click="publishDnsRecords(false)"
              >{{ $t("mail_domains.publish_now") }}</NsButton
            >
          </div>
          <NsInlineNotification
            v-if="error.publishDnsRecords"
            kind="error"
            :title="$t('action.publish-dns-records')"
            :description="error.publishDnsRecords"
            :showCloseButton="false"
          />
          <NsInlineNotification
            v-if="preview"
            kind="info"
            :title="$t('mail_domains.preview_title')"
            :description="$t('mail_domains.preview_description')"
            :showCloseButton="true"
            @close="preview = null"
          />
        </cv-tile>
      </cv-column>
    </cv-row>
    <cv-row v-if="!loading.listDomains && !domains.length">
      <cv-column>
        <cv-tile light>
          <NsEmptyState :title="$t('mail_domains.no_domains')">
            <template #description>{{
              $t("mail_domains.no_domains_description")
            }}</template>
          </NsEmptyState>
        </cv-tile>
      </cv-column>
    </cv-row>
    <cv-row v-for="item in domains" :key="item.domain">
      <cv-column>
        <cv-tile light>
          <div class="domain-header">
            <h4>{{ item.domain }}</h4>
            <cv-tag
              v-if="dnsOf(item)"
              :kind="statusKind(dnsOf(item).status)"
              :label="$t('mail_domains.status_' + dnsOf(item).status)"
            />
            <cv-tag v-if="item.tenant" kind="gray" :label="item.tenant" />
          </div>
          <p v-if="dnsOf(item) && dnsOf(item).zone" class="helper">
            {{ $t("mail_domains.zone", { zone: dnsOf(item).zone }) }}
            <span v-if="dnsOf(item).detail"> · {{ dnsOf(item).detail }}</span>
          </p>
          <p v-else-if="dnsOf(item) && dnsOf(item).detail" class="helper">
            {{ dnsOf(item).detail }}
          </p>
          <table class="bx--data-table bx--data-table--compact records">
            <thead>
              <tr>
                <th>{{ $t("mail_domains.type") }}</th>
                <th>{{ $t("mail_domains.name") }}</th>
                <th>{{ $t("mail_domains.value") }}</th>
                <th>{{ $t("mail_domains.state") }}</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="rec in item.records"
                :key="rec.type + rec.name + rec.value"
              >
                <td>{{ rec.type }}</td>
                <td class="break">{{ rec.name }}</td>
                <td class="break value" :title="rec.purpose">
                  {{ rec.value }}
                  <div class="helper">
                    {{ rec.purpose }}
                    <span v-if="!rec.required"
                      >({{ $t("mail_domains.optional") }})</span
                    >
                  </div>
                </td>
                <td>
                  <span
                    v-if="recordState(item, rec)"
                    :title="recordState(item, rec).detail"
                  >
                    {{
                      $t("mail_domains.record_" + recordState(item, rec).status)
                    }}
                  </span>
                  <span v-else class="helper">{{
                    $t("mail_domains.record_manual")
                  }}</span>
                </td>
              </tr>
            </tbody>
          </table>
        </cv-tile>
      </cv-column>
    </cv-row>
  </cv-grid>
</template>

<script>
import to from "await-to-js";
import { mapState } from "vuex";
import {
  QueryParamService,
  UtilService,
  TaskService,
  IconService,
  PageTitleService,
} from "@nethserver/ns8-ui-lib";
import View20 from "@carbon/icons-vue/es/view/20";
import Upload20 from "@carbon/icons-vue/es/upload/20";

const EMPTY_SETTINGS = {
  parsedmarc_module: "",
  dmarc_tenant: "",
  dns_publish: false,
  dmarc_policy: "none",
  dmarc_rua: "",
  tls_rpt_rua: "",
};

export default {
  name: "MailDomains",
  mixins: [
    TaskService,
    IconService,
    UtilService,
    QueryParamService,
    PageTitleService,
  ],
  pageTitle() {
    return this.$t("mail_domains.title") + " - " + this.appName;
  },
  data() {
    return {
      q: { page: "mail-domains" },
      urlCheckInterval: null,
      View20,
      Upload20,
      domains: [],
      settings: { ...EMPTY_SETTINGS },
      form: { ...EMPTY_SETTINGS },
      dnsPublished: 0,
      preview: null,
      loading: {
        listDomains: false,
        configureMailDomains: false,
        preview: false,
        publish: false,
      },
      error: {
        listDomains: "",
        configureMailDomains: "",
        publishDnsRecords: "",
        parsedmarc_module: "",
        dmarc_tenant: "",
        dmarc_policy: "",
        dmarc_rua: "",
        tls_rpt_rua: "",
      },
    };
  },
  computed: {
    ...mapState(["instanceName", "core", "appName"]),
    busy() {
      return Object.values(this.loading).some((value) => value);
    },
  },
  created() {
    this.listDomains();
  },
  beforeRouteEnter(to, from, next) {
    next((vm) => {
      vm.watchQueryData(vm);
      vm.urlCheckInterval = vm.initUrlBindingForApp(vm, vm.q.page);
    });
  },
  beforeRouteLeave(to, from, next) {
    clearInterval(this.urlCheckInterval);
    next();
  },
  methods: {
    formatTime(seconds) {
      return new Date(seconds * 1000).toLocaleString();
    },
    dnsOf(item) {
      if (this.preview && this.preview[item.domain]) {
        return this.preview[item.domain];
      }
      return item.dns || null;
    },
    recordState(item, rec) {
      const dns = this.dnsOf(item);
      if (!dns || !dns.records) {
        return null;
      }
      return (
        dns.records.find(
          (r) =>
            r.name === rec.name && r.type === rec.type && r.check === rec.check
        ) || null
      );
    },
    statusKind(status) {
      return (
        {
          published: "green",
          in_sync: "green",
          dry_run: "blue",
          unmanaged: "gray",
          not_permitted: "magenta",
          error: "red",
        }[status] || "gray"
      );
    },
    runTask(action, data, onCompleted, onAborted, onValidationFailed) {
      const eventId = this.getUuid();
      this.core.$root.$once(`${action}-aborted-${eventId}`, onAborted);
      this.core.$root.$once(`${action}-completed-${eventId}`, onCompleted);
      if (onValidationFailed) {
        this.core.$root.$once(
          `${action}-validation-failed-${eventId}`,
          onValidationFailed
        );
      }
      return to(
        this.createModuleTaskForApp(this.instanceName, {
          action,
          data,
          extra: {
            title: this.$t("action." + action),
            isNotificationHidden: action === "list-domains",
            eventId,
          },
        })
      );
    },
    async listDomains() {
      this.loading.listDomains = true;
      this.error.listDomains = "";
      const [err] = await this.runTask(
        "list-domains",
        {},
        (taskContext, taskResult) => {
          const output = taskResult.output;
          this.domains = output.domains || [];
          this.settings = { ...EMPTY_SETTINGS, ...(output.settings || {}) };
          this.form = { ...this.settings };
          this.dnsPublished = output.dns_published || 0;
          this.loading.listDomains = false;
        },
        () => {
          this.error.listDomains = this.$t("error.generic_error");
          this.loading.listDomains = false;
        }
      );
      if (err) {
        this.error.listDomains = this.getErrorMessage(err);
        this.loading.listDomains = false;
      }
    },
    async configureMailDomains() {
      this.clearErrors(this);
      this.loading.configureMailDomains = true;
      const [err] = await this.runTask(
        "configure-mail-domains",
        { ...this.form },
        () => {
          this.loading.configureMailDomains = false;
          this.preview = null;
          this.listDomains();
        },
        () => {
          this.error.configureMailDomains = this.$t("error.generic_error");
          this.loading.configureMailDomains = false;
        },
        (validationErrors) => {
          this.loading.configureMailDomains = false;
          let focused = false;
          for (const validationError of validationErrors) {
            const param = validationError.parameter;
            this.error[param] = this.$t(
              "mail_domains." + validationError.error,
              {
                value: validationError.value,
              }
            );
            if (!focused) {
              this.focusElement(param);
              focused = true;
            }
          }
        }
      );
      if (err) {
        this.error.configureMailDomains = this.getErrorMessage(err);
        this.loading.configureMailDomains = false;
      }
    },
    async publishDnsRecords(dryRun) {
      this.error.publishDnsRecords = "";
      const key = dryRun ? "preview" : "publish";
      this.loading[key] = true;
      const [err] = await this.runTask(
        "publish-dns-records",
        { dry_run: dryRun },
        (taskContext, taskResult) => {
          this.loading[key] = false;
          if (dryRun) {
            this.preview = taskResult.output.domains || {};
          } else {
            this.preview = null;
            this.listDomains();
          }
        },
        () => {
          this.error.publishDnsRecords = this.$t("error.generic_error");
          this.loading[key] = false;
        },
        (validationErrors) => {
          this.loading[key] = false;
          this.error.publishDnsRecords = this.$t(
            "mail_domains." + validationErrors[0].error
          );
        }
      );
      if (err) {
        this.error.publishDnsRecords = this.getErrorMessage(err);
        this.loading[key] = false;
      }
    },
  },
};
</script>

<style scoped lang="scss">
@import "../styles/carbon-utils";
.mg-bottom {
  margin-bottom: $spacing-06;
}
.mg-right {
  margin-right: $spacing-05;
}
.maxwidth {
  max-width: 38rem;
}
.helper {
  color: $text-02;
  font-size: 0.875rem;
}
.domain-header {
  display: flex;
  align-items: center;
  gap: $spacing-03;
  margin-bottom: $spacing-03;
}
.records {
  width: 100%;
  margin-top: $spacing-05;
}
.break {
  word-break: break-all;
}
.value {
  font-family: "IBM Plex Mono", monospace;
  font-size: 0.8125rem;
}
</style>
