"""Optional headless browser check. Requires Node, Playwright and Chrome."""

import asyncio
import os

import pytest
import test_session_page as page

case = page.case
setup = page.setup

BROWSER = r"""
const {chromium}=require(process.env.CLEAR402_PLAYWRIGHT || 'playwright');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try{
 const p=await browser.newPage({viewport:{width:375,height:800}});
 p.setDefaultTimeout(12000);
 const errors=[];
 p.on('pageerror',e=>errors.push(e.name));
 const url=process.argv[1];
 await p.route('**/*',r=>new URL(r.request().url()).origin===new URL(url).origin?r.continue():r.abort());
 const fit=async()=>assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 await p.goto(url);
 await fit();
 await p.fill('#amount','100');
 await p.click('#generate');
 const rk=await p.inputValue('#rk'),sk=await p.inputValue('#sk');
 assert(/^rk-[a-f0-9]{64}$/.test(rk)&&/^sk-[a-f0-9]{64}$/.test(sk));
 assert(await p.isDisabled('#request'));
 await p.check('#saved');
 await p.click('#request');
 await p.waitForSelector('#qr');
 await fit();
 assert(await p.evaluate(()=>!localStorage.length&&!sessionStorage.length));
 await p.reload();
 await p.fill('#restoreKey',rk);
 await p.click('#resume');
 await p.waitForSelector('#qr');
 console.log('ready');
 await p.waitForSelector('#settings');
 assert.equal(await p.innerText('#available'),'100');
 assert.equal(await p.inputValue('#sk'),'');
 assert(await p.isHidden('#qr'));
 assert(await p.evaluate(async sk=>(await fetch('/v1/models',{headers:{Authorization:'Bearer '+sk}})).ok,sk));
 await fit();
 await p.reload();
 await p.fill('#restoreKey',sk);
 await p.click('#resume');
 await p.waitForSelector('#topup');
 assert(await p.isVisible('#settings') && await p.isHidden('#sk'));
 assert.equal(await p.inputValue('#model'),'openrouter://qwen/qwen3-coder');
 assert.equal(await p.inputValue('#model1'),'qwen3:8b');
 assert(await p.isHidden('#close') && await p.isHidden('#recover') && await p.isHidden('#refund'));
 assert((await p.innerText('#credit')).includes('cmu-008057f10479383f'));
 await fit();
 assert.equal(await p.getAttribute('#extra','max'),'100000');
 console.log('inspected');
 await p.fill('#extra','100');
 await p.click('#topup');
 await p.waitForSelector('#qr');
 await p.reload();
 await p.fill('#restoreKey',sk);
 await p.click('#resume');
 await p.waitForSelector('#qr');
 assert.equal(await p.innerText('#reserved'),'100');
 console.log('topup');
 await p.waitForFunction(()=>document.querySelector('#available').textContent==='200');
 assert(await p.isHidden('#qr') && await p.isHidden('#close'));
 await p.reload();
 await p.fill('#restoreKey',rk);
 await p.click('#resume');
 await p.click('#close');
 await p.click('#approve');
 await p.waitForSelector('#token');
 assert((await p.inputValue('#token')).startsWith('cashub1'));
 await p.reload();
 await p.fill('#restoreKey',rk);
 await p.click('#resume');
 await p.selectOption('#format','cashuB');
 await p.click('#collect');
 await p.waitForSelector('#token');
 assert((await p.inputValue('#token')).startsWith('cashuB'));
 assert.equal(await p.innerText('#total'),'200 Inference Credits');
 await fit();
 assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
"""


@pytest.mark.asyncio
async def test_page(setup, case, monkeypatch):
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://localhost:11434")
    case.session_page = True
    case.refresh_amount = 100
    async with page.pilot.multi(setup, case) as client:
        proc = await asyncio.create_subprocess_exec(
            "node",
            "-e",
            BROWSER,
            str(client.make_url("/sessions")),
            env=os.environ.copy(),
            stdout=asyncio.subprocess.PIPE,
        )
        try:
            assert await asyncio.wait_for(proc.stdout.readline(), 25) == b"ready\n"
            case.status = "PAID"
            assert await asyncio.wait_for(proc.stdout.readline(), 25) == b"inspected\n"
            case.status = "UNPAID"
            del case.quote_key
            case.session_ref = "e" * 32
            case.request = page.pilot.mint.qr(ref=case.session_ref)
            case.incoming = page.pilot.mint.token(100, "additional")
            case.merge_inputs = [case.incoming, page.pilot.mint.token(100, "fresh")]
            case.combined = 200
            case.replacement = page.pilot.mint.token(200, "together")
            assert await asyncio.wait_for(proc.stdout.readline(), 25) == b"topup\n"
            case.status = "PAID"
            assert await asyncio.wait_for(proc.wait(), 30) == 0
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
        assert case.claims == 2 and len(case.keys) == 2


KEYS_BROWSER = (
    BROWSER.split(" await p.fill('#amount'")[0]
    + r"""
 await p.selectOption('#kind','credit');
 await p.fill('#amount','100');
 await p.click('#generate');
 const rk=await p.inputValue('#rk');
 assert(await p.isHidden('#sk'));
 await p.check('#saved');
 await p.click('#request');
 await p.waitForSelector('#qr');
 console.log('scan');
 await p.waitForSelector('#token');
 const token=await p.inputValue('#token');
 assert(token.startsWith('cashub1'));
 await fit();
 await p.reload();
 await p.fill('#restoreKey',rk);
 await p.click('#resume');
 await p.waitForSelector('#token');
 assert.equal(await p.inputValue('#token'),token);
 await p.reload();
 await p.click('#pasteNew');
 await p.fill('#incoming',token);
 await p.click('#review');
 await p.waitForSelector('#apply');
 assert((await p.innerText('#preview')).includes('100 Inference Credits'));
 await p.click('#apply');
 const sk=await p.inputValue('#sk');
 await p.check('#saved');
 console.log('create');
 await p.click('#request');
 await p.waitForSelector('#settings');
 assert.equal(await p.innerText('#available'),'100');
 await p.reload();
 await p.fill('#restoreKey',sk);
 await p.click('#resume');
 await p.click('#pasteMore');
 await p.fill('#incoming',process.argv[2]);
 await p.click('#review');
 await p.waitForSelector('#apply');
 await fit();
 console.log('add');
 await p.click('#apply');
 await p.waitForFunction(()=>document.querySelector('#available').textContent==='175');
 assert(await p.isHidden('#close'));
 assert(await p.evaluate(()=>!localStorage.length&&!sessionStorage.length));
 await fit();
 assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e.name);process.exitCode=1});
"""
)


@pytest.mark.asyncio
async def test_both_key_types(setup, case):
    async with page.start(setup, case) as client:
        proc = await asyncio.create_subprocess_exec(
            "node",
            "-e",
            KEYS_BROWSER,
            str(client.make_url("/sessions")),
            page.pilot.mint.OLD,
            env=os.environ.copy(),
            stdout=asyncio.subprocess.PIPE,
        )
        try:
            assert await asyncio.wait_for(proc.stdout.readline(), 25) == b"scan\n"
            case.status = "PAID"
            assert await asyncio.wait_for(proc.stdout.readline(), 25) == b"create\n"
            del case.inputs
            case.bad = {"token": page.pilot.mint.token(100, "activated")}
            assert await asyncio.wait_for(proc.stdout.readline(), 25) == b"add\n"
            del case.inputs
            case.refresh_amount = 175
            case.bad = {"token": page.pilot.mint.BOTH}
            assert await asyncio.wait_for(proc.wait(), 25) == 0
            assert case.claims == 1 and len(set(case.keys)) == 3
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()


@pytest.mark.asyncio
async def test_credit_selector_and_topup_mismatch(setup, case):
    import test_session_credits as credits

    mint = page.pilot.mint
    case.extra = [mint.group(case.path, credits.SECOND, credits.f.RECEIVER)]
    case.exchange_credit = credits.SECOND
    async with credits.start(setup, case, [credits.SECOND_ROW]) as client:
        await credits.create(client, credits.SECOND)
        proc = await asyncio.create_subprocess_exec(
            "node", "-e", r"""
const {chromium}=require(process.env.CLEAR402_PLAYWRIGHT || 'playwright');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try{
  const p=await browser.newPage({viewport:{width:375,height:800}});
  p.setDefaultTimeout(8000);
  const [url,key,token,unit]=process.argv.slice(1);
  await p.route('**/*',r=>new URL(r.request().url()).origin===new URL(url).origin?r.continue():r.abort());
  await p.goto(url);
  await p.selectOption('#denomination',{index:1});
  assert.equal(await p.getAttribute('#amount','max'),'100');
  assert.equal(await p.locator('.banner [data-offers]:visible').count(),1);
  assert((await p.innerText('.banner')).includes('2,000,000 output'));
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await p.reload();
  await p.fill('#restoreKey',key);
  await p.click('#resume');
  await p.waitForSelector('#pasteMore');
  assert((await p.inputValue('#denomination')).endsWith(unit));
  assert(await p.isDisabled('#denomination'));
  await p.click('#pasteMore');
  await p.fill('#incoming',token);
  await p.click('#review');
  await p.waitForFunction(()=>document.querySelector('#notice').textContent.includes('does not match'));
  assert(await p.isHidden('#apply'));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
""",
            str(client.make_url("/sessions")),
            credits.SPEND["Authorization"].split()[1],
            mint.OLD,
            credits.SECOND.unit,
        )
        assert await asyncio.wait_for(proc.wait(), 20) == 0
        assert len(case.keys) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("dynamic", [False, True])
async def test_clearcare_without_models(setup, case, dynamic):
    import test_session_independent as care
    import test_session_mints as discovered

    script = BROWSER.split(" await p.fill('#amount'")[0] + r"""
 await p.click('#pasteNew');
 await p.fill('#incoming',process.argv[2]);
 await p.click('#review');
 await p.waitForSelector('#apply');
 assert.match(await p.innerText('#preview'), /ClearCare.*No compatible models/);
 await p.click('#apply');
 const rk=await p.inputValue('#rk');
 await p.check('#saved');
 await p.click('#request');
 await p.waitForSelector('#available');
 assert.equal(await p.innerText('#available'),'75');
 assert.match(await p.innerText('#detail'),/No compatible models/);
 assert(await p.isHidden('#settings'));
 await fit();
 await p.reload();
 await p.fill('#restoreKey',rk);
 await p.click('#resume');
 await p.click('#close');
 await p.click('#approve');
 await p.waitForSelector('#token');
 assert((await p.inputValue('#token')).startsWith('cashub1'));
 assert.match(await p.innerText('#total'),/^75 ClearCare/);
 assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
"""
    start = discovered.start if dynamic else care.start
    async with start(setup, case) as client:
        proc = await asyncio.create_subprocess_exec(
            "node", "-e", script, str(client.make_url("/sessions")),
            care.mint.token(75, "browser", credit=care.CARE),
        )
        assert await asyncio.wait_for(proc.wait(), 25) == 0
