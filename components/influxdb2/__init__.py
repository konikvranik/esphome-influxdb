import re

import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.const import CONF_ID, CONF_PORT, CONF_SENSORS
from esphome.core import CORE
from esphome.core import coroutine_with_priority

DEPENDENCIES = ['network']
AUTO_LOAD = ['network']

influxdb_ns = cg.esphome_ns.namespace('influxdb2')

InfluxDBWriter = influxdb_ns.class_('InfluxDBWriter', cg.Component)

CONF_HOST = 'host'
CONF_ORG_ID = 'orgid'
CONF_TOKEN = 'token'
CONF_BUCKET = 'bucket'
CONF_SEND_TIMEOUT = 'send_timeout'
CONF_TAGS = 'tags'
# CONF_DEVICE = 'device'
CONF_PUBLISH_ALL = 'publish_all'
CONF_IGNORE = 'ignore'
CONF_MEASUREMENT = 'measurement'
CONF_PRECISION = 'precision'
CONF_FIELD_KEY = 'field_key'

SENSOR_SCHEMA = cv.Schema({
    cv.validate_id_name:
        cv.Schema({
            cv.Optional(CONF_IGNORE, default=False): cv.boolean,
            cv.Optional(CONF_MEASUREMENT): cv.string,
            cv.Optional(CONF_TAGS, default={}): cv.Schema({
                cv.string: cv.string
            }),
            cv.Optional(CONF_FIELD_KEY, default='value'): cv.string_strict,
        })
})

CONFIG_SCHEMA = cv.Schema({
    cv.GenerateID(): cv.declare_id(InfluxDBWriter),
    cv.Required(CONF_HOST): cv.domain,
    cv.Optional(CONF_PORT, default=8086): cv.port,
    cv.Required(CONF_ORG_ID): cv.string_strict,
    #    cv.Optional(CONF_DEVICE): cv.string_strict,
    cv.Required(CONF_TOKEN): cv.string_strict,
    cv.Required(CONF_BUCKET): cv.string_strict,
    cv.Optional(CONF_SEND_TIMEOUT, default='500ms'): cv.positive_time_period_milliseconds,
    cv.Optional(CONF_PUBLISH_ALL, default=True): cv.boolean,
    cv.Optional(CONF_TAGS, default={'node': CORE.name}): cv.Schema({
        cv.string: cv.string
    }),
    cv.Optional(CONF_SENSORS, default={}): SENSOR_SCHEMA,
    cv.Optional(CONF_PRECISION, default=8): cv.int_,
    cv.Optional(CONF_FIELD_KEY, default='value'): cv.string_strict,
}).extend(cv.COMPONENT_SCHEMA)


@coroutine_with_priority(40)
async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)

    cg.add(var.set_host(config[CONF_HOST]))
    cg.add(var.set_port(config[CONF_PORT]))
    cg.add(var.set_org_id(config[CONF_ORG_ID]))
    cg.add(var.set_token(config[CONF_TOKEN]))
    cg.add(var.set_bucket(config[CONF_BUCKET]))
    cg.add(var.set_send_timeout(config[CONF_SEND_TIMEOUT]))
    cg.add(var.set_publish_all(config[CONF_PUBLISH_ALL]))
    cg.add(var.set_field_key(config[CONF_FIELD_KEY]))
    cg.add(var.set_tags(join_tags(config[CONF_TAGS])))
    cg.add(var.set_precision(config[CONF_PRECISION]))

    for sensor_id, sensor_config in config[CONF_SENSORS].items():
        if not sensor_config[CONF_IGNORE]:
            tags = join_tags({**config[CONF_TAGS], **sensor_config[CONF_TAGS]})
            field_key = sensor_config[CONF_FIELD_KEY]
            if CONF_MEASUREMENT in sensor_config:
                measurement = f"\"{sensor_config[CONF_MEASUREMENT]}\""
                cg.add(var.add_setup_callback(cg.RawExpression(
                        f"[]() -> EntityBase* {{ {sensor_id}->add_on_state_callback([=](auto state) {{ {config[CONF_ID]}->influxdb_register_entity({sensor_id}, {measurement}, \"{tags}\", \"{field_key}\", state); }}); return {sensor_id}; }}")))
            else:
                cg.add(var.add_setup_callback(cg.RawExpression(
                        f"[]() -> EntityBase* {{ {sensor_id}->add_on_state_callback([=](auto state) {{ char buf[OBJECT_ID_MAX_LEN]; auto sr = {sensor_id}->get_object_id_to(buf); {config[CONF_ID]}->influxdb_register_entity({sensor_id}, sr.str(), \"{tags}\", \"{field_key}\", state); }}); return {sensor_id}; }}")))
        else:
            cg.add(var.add_setup_callback(cg.RawExpression(
                f"[]() -> EntityBase* {{ return {sensor_id}; }}")))

    cg.add_define('USE_INFLUXDB')
    cg.add_global(influxdb_ns.using)


def join_tags(config):
    return ''.join(
        ',{}={}'.format(re.sub(r'\s', r'\\\\\g<0>', tag), re.sub(r'\s', r'\\\\\g<0>', value)) for tag, value in config.items())
