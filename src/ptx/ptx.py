from psd_tools import PSDImage
from xmlschema import XMLSchema
import click
import xmltodict

from pathlib import Path
import os
import re
from xml.dom.minidom import parse

"""
Title: PTX - PSD to XML
Author: antglobes
Purpose: Automate the building of texture definition xml files

ptx [options] -i [photoshop_filepath] -o [xml_filepath]

Options:
    -f [a|o], --file-mode=<a|append, o|overwrite>: 
    -i, --psd: Filepath to the *.psd file used to read layer attributes from.
    -o, --xml: (Optional) Name of the *.xml file to write layer attributes to or Filepath to a valid stalker
        texture definition xml file, if -o not included, psd filename will be used.
    -p [string], --prefix=<string>: (Optional) A string to be prepenned on to the start of each layer name.
    -r, --raw_value: (Optional) Use un-truncated coordinate values i.e x="23.458721" instead of x="23" by default.
    -s [string], --suffix=<string>: (Optional) A string to be appended on to the end of each layer name.
"""

defaults = {
    "file_mode": "append",
    "schema": "stalker_anomaly_texture_definition.xsd",
    "dir_prefix": "ui"
}


def set_file_mode(ctx, param, value):
    if value is None:
        value = defaults["file_mode"]
    match value:
        case "append":
            value = "a"
        case "overwrite":
            value = "w+"
    return value


def set_dir_prefix(ctx, param, value):
    if value is None:
        value = defaults["dir_prefix"]
    return value


def set_texture_id(layer_name: str, prefix: str, suffix: str) -> str:
    if prefix:
        prefix = prefix.endswith("_") and prefix or f"{prefix}_"
        layer_name = f"{prefix}{layer_name}"
    if suffix:
        suffix = suffix.startswith("_") and suffix or f"_{suffix}"
        layer_name = f"{layer_name}{suffix}"
    return layer_name


def build_texture_tags(psd_info: list[dict[str, str | int | float]]) -> list[str]:
    texture_tags = []
    for info in psd_info:
        texture_tags.append(
            f'<texture id="{info["id"]}" x="{info["x"]}" y="{info["y"]}" width="{info["width"]}" height="{info["height"]}"/>'
        )
    return texture_tags


def psd_to_xml_dict(xml: str, dir_prefix: str, psd_info):
    xml_dict = {
        "w": {
            "file": {
                "@name": f"{dir_prefix}\\{Path(xml).stem}",
                "texture": []
            }
        }
    }
    for info in psd_info:
        xml_dict["w"]["file"]["texture"].append({
            "@id": info["id"],
            "@x": info["x"],
            "@y": info["y"],
            "@width": info["width"],
            "@height": info["height"]
        })
    return xml_dict


def print_info(psd: str, dir_prefix: str, psd_info: list[dict[str, str | int | float]]) -> None:
    texture_tags = build_texture_tags(psd_info)
    click.echo("<w>")
    click.echo(f'\t<file name={dir_prefix}\\{Path(psd).stem}>')
    for tag in texture_tags:
        click.echo(f"\t\t{tag}")
    click.echo("\t</file>")
    click.echo("</w>")


@click.command()
@click.option(
    "-d", "--dir-prefix",
    type=click.STRING,
    help='(Optional) Set the directory for attribute name in tag file. By default "ui"',
    callback=set_dir_prefix,
    default=defaults["dir_prefix"],
    required=False
)
@click.option(
    "-f", "--file-mode",
    type=click.Choice(choices=("append", "overwrite")),
    metavar="append, overwrite",
    help="(Optional) Sets the file mode when writing to the xml file, if xml isn't existing valid stalker texture "
         "definition file then this option is ignored.",
    callback=set_file_mode,
    default=defaults["file_mode"],
    required=False
)
@click.option(
    "-i", "--psd",
    type=click.Path(exists=True, file_okay=True, dir_okay=False, readable=True, allow_dash=False),
    help="Filepath to the *.psd file used to read layer attributes from.",
)
@click.option(
    "-o", "--xml",
    type=click.Path(dir_okay=False, allow_dash=False),
    help="(Optional) Name of the *.xml file to write layer attributes to or Filepath to a valid stalker texture "
         "definition xml file, if -o not included, psd filename will be used.",
    required=False
)
@click.option(
    "-p", "--prefix",
    type=click.STRING,
    help="(Optional) A string to be prepended on to the start of each layer name.",
    required=False
)
@click.option(
    "-s", "--suffix",
    type=click.STRING,
    help="(Optional) A string to be appended on to the end of each layer name.",
    required=False
)
@click.option(
    "-dbg", "--debug",
    type=click.BOOL,
    help='(Optional) Display Debugging messages',
    required=False
)
def cli(dir_prefix: str, file_mode: str, psd: str, xml: str, prefix: str, suffix: str, debug: bool):
    if psd is None or not psd.endswith(".psd") or not os.path.exists(psd):
        click.echo("Must give a path to a psd file with -i or --psd")
        return

    if debug:
        click.echo("Using Options:")
        if dir_prefix: click.echo(f"dir prefix: {dir_prefix}")
        click.echo(f"file mode: {file_mode}")
        click.echo(f"psd filepath: {psd}")
        if xml: click.echo(f"xml_filepath: {xml}")
        if prefix: click.echo(f"prefix: {prefix}")
        if suffix: click.echo(f"suffix: {suffix}")


    # Collect psd coordinate info
    psd_info = []
    click.echo(f'Attempting to read: "{psd}"')
    psd_file = PSDImage.open(psd)
    for idx, layer in enumerate(psd_file):
        texture_id = set_texture_id(layer.name, prefix, suffix)
        x = layer.left
        y = layer.top
        width = layer.width
        height = layer.height

        psd_info.append({
            "id": texture_id,
            "x": x,
            "y": y,
            "width": width,
            "height": height,
            })
        if debug: click.echo(f'Got Layer {idx}: "id={texture_id}, x={x}, y={y}, width={width}, height={height}"')


    # Determine if xml file is existing or valid stalker xsd or new file or print to console
    if not xml:
        if debug: click.echo("Writing psd info to stdout")
        print_info(psd, dir_prefix, psd_info)
        return

    if not os.path.exists(xml) or file_mode == "w+":
        xml = xml.endswith(".xml") and xml or f"{Path(xml).parent}//{Path(xml).stem}.xml"
        xml_dict = psd_to_xml_dict(xml, dir_prefix, psd_info)
        with open(xml, "w+") as xml_file:
            click.echo(f"Writing psd info from {psd} to xml file: {xml}")
            xml_file.write(xmltodict.unparse(xml_dict, encoding="windows-1251", full_document=False, pretty=True))
        return

    schema_filepath = os.path.join(os.path.abspath(os.path.dirname(__file__)), defaults["schema"])
    stalker_schema = XMLSchema(schema_filepath)
    if debug: click.echo(f"Checking if {xml} is a valid stalker anomaly texture definition xml file.")
    if stalker_schema.is_valid(xml):
        if debug: click.echo("is valid.")
        with parse(xml) as docs:
            file_tag_name = f"{dir_prefix}\\{Path(xml).stem}"
            file_tags = docs.getElementsByTagName("file")
            targ_tag = file_tags.item(file_tags.length)

            for f_tag in file_tags:
                if f_tag.getAttribute("name") == file_tag_name:
                    targ_tag = f_tag

            for info in psd_info:
                new_texture_tag = docs.createElement("texture")
                for k, v in info.items():
                    new_texture_tag.setAttribute(k, str(v))
                targ_tag.appendChild(new_texture_tag)

            with open(xml, "w") as xml_file:
                action = file_mode == "a" and "Appending" or "Overwriting"
                click.echo(f"{action} {xml} with psd info from {psd}.")
                pretty_file_contents = '\n'.join([line for line in docs.toprettyxml(indent='\t').split('\n') if line.strip()])
                pretty_file_contents = pretty_file_contents.replace('<?xml version="1.0" ?>', "")
                pretty_file_contents = re.sub(r"[\s\t\n]+(?=<w>)", "", pretty_file_contents)
                xml_file.write(pretty_file_contents)

        return

    click.echo("failed to output xml")
