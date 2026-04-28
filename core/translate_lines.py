from core.prompts import generate_shared_prompt, get_prompt_faithfulness, get_prompt_expressiveness
from rich.panel import Panel
from rich.console import Console
from rich.table import Table
from rich import box
from core.utils import *
console = Console()

def valid_translate_result(result: dict, required_keys: list, required_sub_keys: list):
    # Check if result is a dictionary
    if not isinstance(result, dict):
        return {"status": "error", "message": f"Response is not a dictionary, got {type(result)}"}
    
    # Check for the required key
    if not all(key in result for key in required_keys):
        return {"status": "error", "message": f"Missing required key(s): {', '.join(set(required_keys) - set(result.keys()))}"}
    
    # Check for required sub-keys in all items
    for key in result:
        # If the value is a string instead of dict, try to convert it
        if isinstance(result[key], str):
            if required_sub_keys == ['free']:
                # For expressiveness step, convert string to dict with 'free' key
                result[key] = {'free': result[key]}
            elif required_sub_keys == ['direct']:
                # For faithfulness step, assume string is the direct translation
                # We need to check what's expected - this might need more context
                return {"status": "error", "message": f"Item {key} is a string but expected dict with keys {required_sub_keys}"}
        
        # Now check if it's a dict and has required sub-keys
        if not isinstance(result[key], dict):
            return {"status": "error", "message": f"Item {key} is not a dictionary, got {type(result[key])}"}
            
        if not all(sub_key in result[key] for sub_key in required_sub_keys):
            return {"status": "error", "message": f"Missing required sub-key(s) in item {key}: {', '.join(set(required_sub_keys) - set(result[key].keys()))}"}

    return {"status": "success", "message": "Translation completed"}

def translate_lines(lines, previous_content_prompt, after_cotent_prompt, things_to_note_prompt, summary_prompt, index = 0):
    shared_prompt = generate_shared_prompt(previous_content_prompt, after_cotent_prompt, summary_prompt, things_to_note_prompt)

    # Retry translation if the length of the original text and the translated text are not the same, or if the specified key is missing
    def retry_translation(prompt, length, step_name):
        def valid_faith(response_data):
            return valid_translate_result(response_data, [str(i) for i in range(1, length+1)], ['direct'])
        def valid_express(response_data):
            return valid_translate_result(response_data, [str(i) for i in range(1, length+1)], ['free'])
        for retry in range(3):
            if step_name == 'faithfulness':
                result = ask_gpt(prompt+retry* " ", resp_type='json', valid_def=valid_faith, log_title=f'translate_{step_name}')
            elif step_name == 'expressiveness':
                result = ask_gpt(prompt+retry* " ", resp_type='json', valid_def=valid_express, log_title=f'translate_{step_name}')
            if len(lines.split('\n')) == len(result):
                return result
            if retry != 2:
                console.print(f'[yellow]⚠️ {step_name.capitalize()} translation of block {index} failed, Retry...[/yellow]')
        raise ValueError(f'[red]❌ {step_name.capitalize()} translation of block {index} failed after 3 retries. Please check `output/gpt_log/error.json` for more details.[/red]')

    ## Step 1: Faithful to the Original Text
    prompt1 = get_prompt_faithfulness(lines, shared_prompt)
    faith_result = retry_translation(prompt1, len(lines.split('\n')), 'faithfulness')

    for i in faith_result:
        faith_result[i]["direct"] = faith_result[i]["direct"].replace('\n', ' ')

    # If reflect_translate is False or not set, use faithful translation directly
    reflect_translate = load_key('reflect_translate')
    if not reflect_translate:
        # If reflect_translate is False or not set, use faithful translation directly
        translate_result = "\n".join([faith_result[i]["direct"].strip() for i in faith_result])
        
        table = Table(title="Translation Results", show_header=False, box=box.ROUNDED)
        table.add_column("Translations", style="bold")
        for i, key in enumerate(faith_result):
            table.add_row(f"[cyan]Origin:  {faith_result[key]['origin']}[/cyan]")
            table.add_row(f"[magenta]Direct:  {faith_result[key]['direct']}[/magenta]")
            if i < len(faith_result) - 1:
                table.add_row("[yellow]" + "-" * 50 + "[/yellow]")
        
        console.print(table)
        return translate_result, lines

    ## Step 2: Express Smoothly  
    prompt2 = get_prompt_expressiveness(faith_result, lines, shared_prompt)
    express_result = retry_translation(prompt2, len(lines.split('\n')), 'expressiveness')

    table = Table(title="Translation Results", show_header=False, box=box.ROUNDED)
    table.add_column("Translations", style="bold")
    
    # Debug: Check the structure of express_result if there are issues
    if any(not isinstance(express_result[key], dict) for key in express_result):
        console.print(f"[yellow]Debug: Detected non-dict values in express_result, attempting to fix...[/yellow]")
        for key in express_result:
            if isinstance(express_result[key], str):
                express_result[key] = {'free': express_result[key]}
    
    for i, key in enumerate(express_result):
        # Add safety checks
        if not isinstance(express_result[key], dict):
            console.print(f"[red]Error: express_result[{key}] is not a dict, skipping...[/red]")
            continue
        
        # Check if required keys exist in both results
        if key not in faith_result:
            console.print(f"[red]Warning: key {key} not found in faith_result[/red]")
            continue
            
        if not isinstance(faith_result[key], dict):
            console.print(f"[red]Warning: faith_result[{key}] is not a dict[/red]")
            continue
            
        if 'origin' not in faith_result[key] or 'direct' not in faith_result[key]:
            console.print(f"[red]Warning: missing 'origin' or 'direct' in faith_result[{key}][/red]")
            continue
            
        if 'free' not in express_result[key]:
            console.print(f"[red]Warning: missing 'free' in express_result[{key}][/red]")
            continue
            
        table.add_row(f"[cyan]Origin:  {faith_result[key]['origin']}[/cyan]")
        table.add_row(f"[magenta]Direct:  {faith_result[key]['direct']}[/magenta]")
        table.add_row(f"[green]Free:    {express_result[key]['free']}[/green]")
        if i < len(express_result) - 1:
            table.add_row("[yellow]" + "-" * 50 + "[/yellow]")

    console.print(table)

    # Build translate_result with safety checks
    translate_lines_list = []
    for i in express_result:
        if isinstance(express_result[i], dict) and 'free' in express_result[i]:
            translate_lines_list.append(express_result[i]["free"].replace('\n', ' ').strip())
        elif isinstance(express_result[i], str):
            # If it's a string, use it directly as the translation
            translate_lines_list.append(express_result[i].replace('\n', ' ').strip())
        else:
            console.print(f"[red]Warning: Skipping malformed translation result for index {i}[/red]")
            translate_lines_list.append("")  # Add empty string to maintain length
    
    translate_result = "\n".join(translate_lines_list)

    if len(lines.split('\n')) != len(translate_result.split('\n')):
        console.print(Panel(f'[red]❌ Translation of block {index} failed, Length Mismatch, Please check `output/gpt_log/translate_expressiveness.json`[/red]'))
        raise ValueError(f'Origin ···{lines}···,\nbut got ···{translate_result}···')

    return translate_result, lines


if __name__ == '__main__':
    # test e.g.
    lines = '''All of you know Andrew Ng as a famous computer science professor at Stanford.
He was really early on in the development of neural networks with GPUs.
Of course, a creator of Coursera and popular courses like deeplearning.ai.
Also the founder and creator and early lead of Google Brain.'''
    previous_content_prompt = None
    after_cotent_prompt = None
    things_to_note_prompt = None
    summary_prompt = None
    translate_lines(lines, previous_content_prompt, after_cotent_prompt, things_to_note_prompt, summary_prompt)