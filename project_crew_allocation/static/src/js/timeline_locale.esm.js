/** @odoo-module **/

import {TimelineRenderer} from "@web_timeline/views/timeline/timeline_renderer.esm";
import {user} from "@web/core/user";
import {patch} from "@web/core/utils/patch";

// O vis-timeline aplica o locale do moment.js de forma global. Sem uma opção
// `locale` válida, o último idioma carregado na biblioteca (ucraniano, no
// caso) vira o padrão dos rótulos. Fixamos "en" para o moment e geramos os
// rótulos de data com a API Intl do navegador, no idioma do usuário. Assim o
// texto dos meses e dias segue o idioma do Odoo, sem listas por idioma.

function userLocale() {
    return (user.lang || "en-US").replace("_", "-");
}

// O vis-timeline entrega datas como objetos do moment.js, não como Date.
function toJsDate(date) {
    return typeof date?.toDate === "function" ? date.toDate() : new Date(date);
}

function intlPart(date, options) {
    return new Intl.DateTimeFormat(userLocale(), options).format(date);
}

function pad(value, size = 2) {
    return String(value).padStart(size, "0");
}

// ISO 8601: semana começa na segunda e a semana 1 é a que tem a primeira quinta.
function isoWeek(date) {
    const d = new Date(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()));
    const day = d.getUTCDay() || 7;
    d.setUTCDate(d.getUTCDate() + 4 - day);
    const yearStart = new Date(Date.UTC(d.getUTCFullYear(), 0, 1));
    return Math.ceil(((d - yearStart) / 86400000 + 1) / 7);
}

// Rótulos menores (linha de baixo), no mesmo padrão do vis-timeline.
function minorLabel(rawDate, scale) {
    const date = toJsDate(rawDate);
    switch (scale) {
        case "millisecond":
            return pad(date.getMilliseconds(), 3);
        case "second":
            return String(date.getSeconds());
        case "minute":
        case "hour":
            return `${pad(date.getHours())}:${pad(date.getMinutes())}`;
        case "weekday":
            return `${intlPart(date, {weekday: "short"})} ${date.getDate()}`;
        case "day":
            return String(date.getDate());
        case "week":
            return String(isoWeek(date));
        case "month":
            return intlPart(date, {month: "short"});
        case "year":
            return String(date.getFullYear());
        default:
            return "";
    }
}

// Rótulos maiores (linha de cima), no mesmo padrão do vis-timeline.
function majorLabel(rawDate, scale) {
    const date = toJsDate(rawDate);
    const monthLong = intlPart(date, {month: "long"});
    const year = date.getFullYear();
    switch (scale) {
        case "millisecond":
            return `${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(
                date.getSeconds()
            )}`;
        case "second":
            return `${date.getDate()} ${monthLong} ${pad(date.getHours())}:${pad(
                date.getMinutes()
            )}`;
        case "minute":
        case "hour":
            return `${intlPart(date, {
                weekday: "short",
            })} ${date.getDate()} ${monthLong}`;
        case "weekday":
        case "day":
        case "week":
            return `${monthLong} ${year}`;
        case "month":
            return String(year);
        default:
            return "";
    }
}

patch(TimelineRenderer.prototype, {
    init_timeline(...args) {
        this.options.locale = "en";
        this.options.format = {
            minorLabels: minorLabel,
            majorLabels: majorLabel,
        };
        return super.init_timeline(...args);
    },

    // O web_timeline sempre cria a linha "UNASSIGNED" (id -1), mesmo vazia.
    // Ela só deve aparecer quando há registros sem o campo de agrupamento.
    async split_groups(records) {
        const groups = await super.split_groups(records);
        const field = this.model.last_group_bys[0];
        if (!field) {
            return groups;
        }
        const hasUnassigned = records.some(
            (record) => !(Array.isArray(record[field]) && record[field].length)
        );
        return groups.filter((group) => group.id !== -1 || hasUnassigned);
    },
});
